from django.contrib.auth import get_user_model
from django.utils import timezone
from ninja import Router
from ninja.throttling import AnonRateThrottle
from web3 import Web3

from management.auth import create_access_token
from management.jwt_auth import jwt_auth
from management.models import WalletNonce
from management.role import get_wallet_role
from management.schemas import (
    ErrorSchema,
    LoginChallengeSchema,
    LoginResponseSchema,
    WalletLoginSchema,
    WalletSchema,
)
from management.wallet import login_message, recover_wallet

router = Router(tags=["Authentication"])

User = get_user_model()

INVALID_LOGIN = "Login signature is invalid or expired. Request a new nonce and sign again."


@router.post(
    "/nonce",
    response={200: LoginChallengeSchema, 400: ErrorSchema},
    throttle=[AnonRateThrottle("10/m")],
)
def login_nonce(request, payload: WalletSchema):
    try:
        wallet = Web3.to_checksum_address(payload.wallet_address)
    except ValueError:
        return 400, {"message": "Invalid wallet address"}

    WalletNonce.objects.filter(expires_at__lte=timezone.now()).delete()

    challenge = WalletNonce.objects.create(
        wallet_address=wallet.lower(),
        nonce=WalletNonce.generate_nonce(),
        expires_at=WalletNonce.expiry_time(),
    )

    return {"nonce": challenge.nonce, "message": login_message(challenge.nonce)}


@router.post(
    "/login",
    response={200: LoginResponseSchema, 400: ErrorSchema, 401: ErrorSchema},
    throttle=[AnonRateThrottle("10/m")],
)
def wallet_login(request, payload: WalletLoginSchema):

    try:
        wallet = Web3.to_checksum_address(
            payload.wallet_address
        )
    except ValueError:
        return 400, {
            "message": "Invalid wallet address"
        }

    challenge = WalletNonce.objects.filter(
        nonce=payload.nonce,
        wallet_address=wallet.lower(),
        used=False,
        expires_at__gt=timezone.now(),
    ).first()

    if challenge is None:
        return 401, {"message": INVALID_LOGIN}

    try:
        signer = recover_wallet(payload.signature, login_message(challenge.nonce))
    except Exception:
        return 401, {"message": INVALID_LOGIN}

    if signer != wallet.lower():
        return 401, {"message": INVALID_LOGIN}

    if not WalletNonce.objects.filter(pk=challenge.pk, used=False).update(used=True):
        return 401, {"message": INVALID_LOGIN}

    # Get current role from blockchain
    role = get_wallet_role(wallet)

    # Create user if it doesn't exist
    user, created = User.objects.get_or_create(
        wallet_address=wallet.lower(),
        defaults={
            "role": role,
        },
    )

    # Always keep the database role in sync with blockchain
    if not created and user.role != role:
        user.role = role
        user.save(update_fields=["role"])

    token = create_access_token(user)

    return {
        "access_token": token,
        "role": role,
        "wallet_address": wallet,
    }


@router.get(
    "/me",
    auth=jwt_auth,
)
def me(request):
    user = request.auth

    return {
        "id": str(user.id),
        "wallet_address": user.wallet_address,
        "role": user.role,
    }
