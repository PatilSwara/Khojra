import { useEffect, useState } from "react";
import {
  type HardConstraints,
  type Profile,
  type WorkMode,
  formatLabel,
  splitList,
} from "./types";

type Draft = {
  skills: string;
  graduation_year: string;
  preferred_roles: string[];
  preferred_locations: string;
  preferred_work_modes: WorkMode[];
  max_duration_months: string;
  min_stipend_monthly_inr: string;
  hard_constraints: HardConstraints;
};

const roleFamilies = [
  "backend",
  "frontend",
  "data",
  "ai",
  "software",
  "qa",
] as const;
const isRoleFamily = (value: string): value is (typeof roleFamilies)[number] =>
  roleFamilies.includes(value as (typeof roleFamilies)[number]);

function toDraft(profile: Profile): Draft {
  return {
    skills: profile.skills.join(", "),
    graduation_year: profile.graduation_year?.toString() || "",
    preferred_roles: profile.preferred_roles,
    preferred_locations: profile.preferred_locations.join(", "),
    preferred_work_modes: profile.preferred_work_modes,
    max_duration_months: profile.max_duration_months?.toString() || "",
    min_stipend_monthly_inr: profile.min_stipend_monthly_inr?.toString() || "",
    hard_constraints: profile.hard_constraints,
  };
}

function toProfile(draft: Draft, original: Profile): Profile {
  return {
    skills: splitList(draft.skills),
    graduation_year: draft.graduation_year
      ? Number(draft.graduation_year)
      : null,
    country_code: original.country_code,
    preferred_roles: draft.preferred_roles,
    preferred_locations: splitList(draft.preferred_locations),
    preferred_work_modes: draft.preferred_work_modes,
    max_duration_months: draft.max_duration_months
      ? Number(draft.max_duration_months)
      : null,
    min_stipend_monthly_inr: draft.min_stipend_monthly_inr
      ? Number(draft.min_stipend_monthly_inr)
      : null,
    hard_constraints: {
      duration:
        Boolean(draft.max_duration_months) && draft.hard_constraints.duration,
      stipend:
        Boolean(draft.min_stipend_monthly_inr) &&
        draft.hard_constraints.stipend,
      location:
        splitList(draft.preferred_locations).length > 0 &&
        draft.hard_constraints.location,
      work_mode:
        draft.preferred_work_modes.length > 0 &&
        draft.hard_constraints.work_mode,
    },
  };
}

export function ProfileEditor({
  profile,
  onSave,
  onDiscover,
  onReset,
}: {
  profile: Profile;
  onSave: (profile: Profile) => Promise<void>;
  onDiscover: () => void;
  onReset: () => Promise<void>;
}) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(profile));
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [messageError, setMessageError] = useState(false);
  const [resetExpanded, setResetExpanded] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetMessage, setResetMessage] = useState("");
  const [resetError, setResetError] = useState(false);
  useEffect(() => {
    const empty =
      !profile.skills.length &&
      !profile.preferred_roles.length &&
      !profile.preferred_locations.length &&
      profile.graduation_year === null;
    let legacy: {
      skills?: string;
      graduation?: string;
      roles?: string;
      locations?: string;
    } | null = null;
    try {
      legacy = JSON.parse(
        localStorage.getItem("khojra-profile-draft") || "null",
      );
    } catch {
      // A malformed old draft must not prevent profile editing.
    }
    if (empty && legacy) {
      setDraft({
        ...toDraft(profile),
        skills: legacy.skills || "",
        graduation_year: legacy.graduation || "",
        preferred_roles: splitList(legacy.roles || "")
          .map((role) => role.toLowerCase())
          .filter(isRoleFamily),
        preferred_locations: legacy.locations || "",
      });
      setMessage(
        "We found an earlier browser draft. Save it to keep these preferences.",
      );
      setMessageError(false);
    } else {
      setDraft(toDraft(profile));
    }
  }, [profile]);
  function set<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft((current) => {
      const next = { ...current, [key]: value };
      return {
        ...next,
        hard_constraints: {
          duration:
            Boolean(next.max_duration_months) && next.hard_constraints.duration,
          stipend:
            Boolean(next.min_stipend_monthly_inr) &&
            next.hard_constraints.stipend,
          location:
            splitList(next.preferred_locations).length > 0 &&
            next.hard_constraints.location,
          work_mode:
            next.preferred_work_modes.length > 0 &&
            next.hard_constraints.work_mode,
        },
      };
    });
    setMessage("");
    setMessageError(false);
  }
  function setHard(key: keyof HardConstraints, value: boolean) {
    setDraft((current) => ({
      ...current,
      hard_constraints: { ...current.hard_constraints, [key]: value },
    }));
    setMessage("");
    setMessageError(false);
  }
  function toggleMode(mode: WorkMode) {
    set(
      "preferred_work_modes",
      draft.preferred_work_modes.includes(mode)
        ? draft.preferred_work_modes.filter((item) => item !== mode)
        : [...draft.preferred_work_modes, mode],
    );
  }
  function toggleRole(role: (typeof roleFamilies)[number]) {
    set(
      "preferred_roles",
      draft.preferred_roles.includes(role)
        ? draft.preferred_roles.filter((item) => item !== role)
        : [...draft.preferred_roles, role],
    );
  }
  async function save(event: React.FormEvent) {
    event.preventDefault();
    const next = toProfile(draft, profile);
    const hard = next.hard_constraints;
    if (
      (hard.location && !next.preferred_locations.length) ||
      (hard.work_mode && !next.preferred_work_modes.length) ||
      (hard.duration && next.max_duration_months === null) ||
      (hard.stipend && next.min_stipend_monthly_inr === null)
    ) {
      setMessage("Add a value for every requirement marked must match.");
      setMessageError(true);
      return;
    }
    setSaving(true);
    try {
      await onSave(next);
      try {
        localStorage.removeItem("khojra-profile-draft");
      } catch {
        // The server save succeeded even if browser storage is unavailable.
      }
      setMessage("Profile saved. Your matches now use these preferences.");
      setMessageError(false);
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not save profile.",
      );
      setMessageError(true);
    } finally {
      setSaving(false);
    }
  }
  async function resetDemo() {
    setResetting(true);
    setResetMessage("");
    setResetError(false);
    try {
      await onReset();
      setResetExpanded(false);
      setResetMessage(
        "Fresh local demo started. Profile and saved jobs were cleared.",
      );
    } catch (error) {
      setResetMessage(
        error instanceof Error
          ? error.message
          : "Could not reset the local demo.",
      );
      setResetError(true);
    } finally {
      setResetting(false);
    }
  }
  return (
    <section className="profile">
      <p className="eyebrow">YOUR MATCHING PROFILE</p>
      <h1>
        What works for you<span>.</span>
      </h1>
      <p>
        Preferences help order results. “Must match” removes confirmed
        conflicts; missing job details remain visible unless you choose
        confirmed matches only.
      </p>
      <form onSubmit={save}>
        <div className="profile-grid">
          <div className="profile-field">
            <label htmlFor="profile-skills">Skills</label>
            <input
              id="profile-skills"
              value={draft.skills}
              onChange={(event) => set("skills", event.target.value)}
              placeholder="Python, SQL, FastAPI"
              maxLength={300}
            />
            <small>Separate skills with commas.</small>
          </div>
          <div className="profile-field">
            <label htmlFor="graduation-year">Graduation year</label>
            <input
              id="graduation-year"
              type="number"
              min="2020"
              max="2040"
              value={draft.graduation_year}
              onChange={(event) => set("graduation_year", event.target.value)}
              placeholder="2028"
            />
          </div>
          <fieldset className="mode-group role-group">
            <legend>Preferred roles</legend>
            <div className="mode-options">
              {roleFamilies.map((role) => (
                <label className="check" key={role}>
                  <input
                    type="checkbox"
                    checked={draft.preferred_roles.includes(role)}
                    onChange={() => toggleRole(role)}
                  />
                  {formatLabel(role)}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="profile-field">
            <label htmlFor="preferred-locations">Preferred locations</label>
            <input
              id="preferred-locations"
              value={draft.preferred_locations}
              onChange={(event) =>
                set("preferred_locations", event.target.value)
              }
              placeholder="Bengaluru, Pune"
              maxLength={200}
            />
            <small>Listings restricted outside India are excluded.</small>
          </div>
        </div>
        <label className="check requirement">
          <input
            type="checkbox"
            checked={draft.hard_constraints.location}
            disabled={splitList(draft.preferred_locations).length === 0}
            onChange={(event) => setHard("location", event.target.checked)}
          />
          Locations must match
        </label>
        <fieldset className="mode-group">
          <legend>Preferred work modes</legend>
          <div className="mode-options">
            {(["onsite", "hybrid", "remote"] as WorkMode[]).map((mode) => (
              <label className="check" key={mode}>
                <input
                  type="checkbox"
                  checked={draft.preferred_work_modes.includes(mode)}
                  onChange={() => toggleMode(mode)}
                />
                {formatLabel(mode)}
              </label>
            ))}
          </div>
          <label className="check requirement">
            <input
              type="checkbox"
              checked={draft.hard_constraints.work_mode}
              disabled={draft.preferred_work_modes.length === 0}
              onChange={(event) => setHard("work_mode", event.target.checked)}
            />
            Work mode must match
          </label>
        </fieldset>
        <div className="profile-grid">
          <div className="profile-field">
            <label htmlFor="max-duration">Maximum duration (months)</label>
            <input
              id="max-duration"
              type="number"
              min="1"
              max="24"
              value={draft.max_duration_months}
              onChange={(event) =>
                set("max_duration_months", event.target.value)
              }
              placeholder="3"
            />
            <label className="inline-check">
              <input
                type="checkbox"
                checked={draft.hard_constraints.duration}
                disabled={!draft.max_duration_months}
                onChange={(event) => setHard("duration", event.target.checked)}
              />
              Duration must match
            </label>
          </div>
          <div className="profile-field">
            <label htmlFor="min-stipend">Minimum monthly stipend (₹)</label>
            <input
              id="min-stipend"
              type="number"
              min="0"
              max="1000000"
              value={draft.min_stipend_monthly_inr}
              onChange={(event) =>
                set("min_stipend_monthly_inr", event.target.value)
              }
              placeholder="15000"
            />
            <label className="inline-check">
              <input
                type="checkbox"
                checked={draft.hard_constraints.stipend}
                disabled={!draft.min_stipend_monthly_inr}
                onChange={(event) => setHard("stipend", event.target.checked)}
              />
              Stipend must match
            </label>
          </div>
        </div>
        <div className="profile-actions">
          <button className="primary" disabled={saving || resetting}>
            {saving ? "Saving…" : "Save profile"}
          </button>
          <button type="button" onClick={onDiscover} disabled={resetting}>
            View matches
          </button>
        </div>
        <p className="form-message" role={messageError ? "alert" : "status"}>
          {message}
        </p>
      </form>
      <section className="reset-panel" aria-labelledby="reset-title">
        <h2 id="reset-title">Reset local demo data</h2>
        <p>
          Delete this anonymous profile and its saved jobs from the local demo.
          This cannot be undone.
        </p>
        {resetExpanded ? (
          <div className="reset-confirm">
            <p>
              Delete your profile and saved jobs, then start a fresh local demo?
            </p>
            <div className="profile-actions">
              <button
                type="button"
                className="danger"
                disabled={resetting || saving}
                onClick={resetDemo}
              >
                {resetting ? "Resetting…" : "Delete profile and saved jobs"}
              </button>
              <button
                type="button"
                disabled={resetting}
                onClick={() => {
                  setResetExpanded(false);
                  setResetMessage("");
                }}
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            disabled={saving}
            onClick={() => {
              setResetExpanded(true);
              setResetMessage("");
            }}
          >
            Reset local demo data
          </button>
        )}
        {resetMessage && (
          <p role={resetError ? "alert" : "status"} className="form-message">
            {resetMessage}
          </p>
        )}
      </section>
      <p className="help">
        Demo access is tied to an anonymous cookie in this browser. Clearing
        that cookie will lose access to this saved profile. This is not a
        production sign-in system.
      </p>
    </section>
  );
}
