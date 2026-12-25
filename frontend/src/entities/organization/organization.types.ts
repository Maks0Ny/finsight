export type Organization = {
  id: number;
  name: string;
  slug: string;
  base_currency: string;
  status: string;
  timezone: string;
  language: string;
  created_by_user_id: number;
  created_at: string;
  updated_at: string;
};

export type MemberRole = "owner" | "analyst" | "viewer";

export type OrganizationMember = {
  user_id: number;
  name: string;
  second_name: string;
  role: MemberRole;
  joined_at: string;
};
