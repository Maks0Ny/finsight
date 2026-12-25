import type { MemberRole } from "../../../entities/organization/organization.types";

export type AddMemberRequest = {
  user_id: number;
  role: Exclude<MemberRole, "owner">;
};

export const roleNames: Record<MemberRole, string> = {
  owner: "Владелец",
  analyst: "Аналитик",
  viewer: "Наблюдатель",
};
