export type WorkMode = "onsite" | "remote" | "hybrid";

export type Job = {
  id: string;
  title: string;
  company: string;
  description: string;
  skills: string[];
  location: string;
  work_mode: string;
  role: string;
  duration_months: number | null;
  stipend_monthly_inr: number | null;
  graduation_years: number[] | null;
  eligible_countries: string[] | null;
  status: string;
  synthetic: boolean;
  url: string;
  imported_at: string;
  source_provider?: string | null;
  source_publisher?: string | null;
  source_country?: string | null;
  posted_at?: string | null;
  observed_at?: string | null;
  salary_currency?: string | null;
  salary_period?: string | null;
};

export type HardConstraints = {
  duration: boolean;
  stipend: boolean;
  location: boolean;
  work_mode: boolean;
};

export type Profile = {
  skills: string[];
  graduation_year: number | null;
  country_code: string;
  preferred_roles: string[];
  preferred_locations: string[];
  preferred_work_modes: WorkMode[];
  max_duration_months: number | null;
  min_stipend_monthly_inr: number | null;
  hard_constraints: HardConstraints;
};

export type Check = {
  field: string;
  status: "compatible" | "incompatible" | "unknown";
  reason: string;
};
export type Reason = {
  kind: "match" | "unknown" | "gap";
  text: string;
  evidence_field: string;
};
export type Match = {
  job: Job;
  eligibility: {
    status: "compatible" | "unknown";
    checks: Check[];
  };
  ranking: {
    score: number;
    components: Record<string, number>;
  };
  reasons: Reason[];
  saved: boolean;
};
export type PageResponse<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  mode: string;
  synthetic: boolean;
};
export type BaselineFilters = {
  location: string;
  role: string;
  work_mode: string;
  max_duration: string;
  min_stipend: string;
  include_unknown: boolean;
};
export const emptyFilters: BaselineFilters = {
  location: "",
  role: "",
  work_mode: "",
  max_duration: "",
  min_stipend: "",
  include_unknown: true,
};

export const formatMoney = (value: number | null) =>
  value === null
    ? "Stipend not stated"
    : `₹${value.toLocaleString("en-IN")} / month`;
export const formatLabel = (value: string) =>
  ({ onsite: "On-site", ai: "AI", qa: "QA" })[
    value as "onsite" | "ai" | "qa"
  ] || value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
export const splitList = (value: string) => [
  ...new Map(
    value
      .split(",")
      .map((part) => part.trim())
      .filter(Boolean)
      .map((part) => [part.toLowerCase(), part]),
  ).values(),
];
