from ninja import Schema


class WalletSchema(Schema):
    wallet_address: str


class WalletLoginSchema(Schema):
    wallet_address: str
    nonce: str
    signature: str


class LoginChallengeSchema(Schema):
    nonce: str
    message: str


class LoginResponseSchema(Schema):
    access_token: str
    role: str
    wallet_address: str


class ErrorSchema(Schema):
    message: str


class MessageSchema(Schema):
    message: str
    tx_hash: str
    status: int
