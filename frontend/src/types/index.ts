export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: string;
  role_label: string;
  unit_id: number | null;
  unit_name: string | null;
  is_active: boolean;
  last_login_at?: string | null;
}

export interface ProductionUnit {
  id: number;
  code: string;
  name: string;
  unit_type: string;
  location: string;
  district: string;
  capacity_bags: number;
  lead_contact_name: string | null;
  status: string;
  notes?: string | null;
}

export interface Provenance {
  mode: string;
  is_illustrative_seed: boolean;
  label: string;
}

export interface DemoAccount {
  username: string;
  password: string;
  role: string;
  role_label: string;
  full_name: string;
  unit_code: string | null;
}

export interface AuthMeta {
  app_name: string;
  technical_name: string;
  allow_demo_login_hints: boolean;
  provenance: Provenance;
  demo_accounts: DemoAccount[];
}

export const ROLE_CAN_WRITE_PROD = new Set(["admin", "technical_officer", "community_leader", "data_entry"]);
export const ROLE_CAN_MANAGE_IOT = new Set(["admin", "iot_officer", "technical_officer"]);
export const ROLE_CAN_ADMIN_USERS = new Set(["admin"]);
export const ROLE_CAN_VIEW_AUDIT = new Set(["admin", "project_manager"]);
export const ROLE_CAN_ASSESS_SMS = new Set(["admin", "technical_officer", "community_leader"]);
export const ROLE_CAN_ACK_ALERTS = new Set(["admin", "project_manager", "technical_officer", "iot_officer", "community_leader"]);
export const ROLE_CAN_GEN_REPORTS = new Set(["admin", "project_manager", "technical_officer", "community_leader"]);

