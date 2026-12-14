import { Contract, ZeroAddress } from "ethers";

export const ROLE_MANAGER_ABI = [
  "function getAllBanks() external view returns (address[])",
  "function isBank(address user) external view returns (bool)",
];

export async function readOnlyRoleManager(
  registry: Contract,
): Promise<Contract> {
  const address: string = await registry.roleManager();

  if (address === ZeroAddress) {
    throw new Error(
      "The KYC registry is not wired to a RoleManager — redeploy the contracts.",
    );
  }

  return new Contract(address, ROLE_MANAGER_ABI, registry.runner);
}

export async function fetchWhitelistedBanks(
  registry: Contract,
): Promise<string[]> {
  const roleManager = await readOnlyRoleManager(registry);
  const banks: string[] = await roleManager.getAllBanks();
  return [...banks];
}
