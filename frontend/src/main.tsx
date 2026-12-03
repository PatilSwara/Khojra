import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
type Job = {
  id: string;
  title: string;
  company: string;
  description: string;
  skills: string[];
  location: string;
  work_mode: string;
  duration_months: number | null;
  stipend_monthly_inr: number | null;
  graduation_years: number[] | null;
  eligible_countries: string[] | null;
  imported_at: string;
};
type Profile = {
  skills: string;
  graduation: string;
  roles: string;
  locations: string;
};
type Filters = {
  location: string;
  role: string;
  work_mode: string;
  max_duration: string;
  min_stipend: string;
  include_unknown: boolean;
};
const emptyFilters: Filters = {
  location: "",
  role: "",
  work_mode: "",
  max_duration: "",
  min_stipend: "",
  include_unknown: true,
};
const emptyProfile: Profile = {
  skills: "",
  graduation: "2028",
  roles: "",
  locations: "",
};
const money = (v: number | null) =>
  v === null ? "Stipend not stated" : `₹${v.toLocaleString("en-IN")} / month`;
const label = (v: string) =>
  (({ onsite: "On-site", ai: "AI", qa: "QA" }) as Record<string, string>)[v] ||
  v.charAt(0).toUpperCase() + v.slice(1);
function App() {
  const [view, setView] = useState<"search" | "profile">("search");
  const [query, setQuery] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [page, setPage] = useState(1);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [locations, setLocations] = useState<string[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [selected, setSelected] = useState<Job | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [profile, setProfile] = useState<Profile>(() => {
    try {
      return {
        ...emptyProfile,
        ...JSON.parse(localStorage.getItem("khojra-profile-draft") || "{}"),
      };
    } catch {
      return emptyProfile;
    }
  });
  const [notice, setNotice] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    fetch("/api/facets")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((d) => {
        setLocations(d.locations);
        setRoles(d.roles);
      })
      .catch(() => {});
  }, [retry]);
  useEffect(() => {
    const c = new AbortController();
    setBusy(true);
    setError("");
    const params = new URLSearchParams({
      q: submitted,
      page: String(page),
      page_size: "6",
      include_unknown: String(filters.include_unknown),
    });
    Object.entries(filters).forEach(([key, value]) => {
      if (typeof value === "string" && value) params.set(key, value);
    });
    fetch("/api/search?" + params, { signal: c.signal })
      .then(async (r) => {
        if (!r.ok)
          throw Error("Check that the local backend and database are running.");
        return r.json();
      })
      .then((d) => {
        setJobs(d.items);
        setTotal(d.total);
      })
      .catch((e) => {
        if (e.name !== "AbortError") setError(e.message);
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy(false);
      });
    return () => c.abort();
  }, [submitted, filters, page, retry]);
  useEffect(() => {
    if (selected) dialog.current?.showModal();
  }, [selected]);
  function change<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((f) => ({ ...f, [key]: value }));
    setPage(1);
  }
  function clear() {
    setFilters(emptyFilters);
    setQuery("");
    setSubmitted("");
    setPage(1);
  }
  return (
    <>
      <header>
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setView("search");
          }}
        >
          <span className="brandmark">k</span>khojra
          <span className="stage">LOCAL PREVIEW</span>
        </a>
        <nav aria-label="Main navigation">
          <button
            className={view === "search" ? "active" : ""}
            onClick={() => setView("search")}
          >
            Discover
          </button>
          <button
            className={view === "profile" ? "active" : ""}
            onClick={() => setView("profile")}
          >
            Your profile
          </button>
        </nav>
        <span className="offline">
          <i />
          Jobs API disabled
        </span>
      </header>
      <main>
        <div className="demo">
          <strong>Synthetic data only</strong>
          <span>
            Fictional opportunities for testing. No applications or external API
            calls.
          </span>
        </div>
        {view === "search" ? (
          <>
            <section className="intro">
              <p className="eyebrow">YOUR NEXT CHAPTER STARTS WITH A SEARCH</p>
              <h1>
                Find your starting point<span>.</span>
              </h1>
              <p>
                Explore internships by role, skills and location. Less noise,
                more clarity.
              </p>
            </section>
            <form
              className="searchbar"
              onSubmit={(e) => {
                e.preventDefault();
                setSubmitted(query);
                setPage(1);
              }}
            >
              <label className="sr-only" htmlFor="search">
                Search internships
              </label>
              <span aria-hidden="true">⌕</span>
              <input
                id="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                maxLength={200}
                placeholder="Try Python, backend or data engineering"
              />
              <button className="primary">Search internships ↗</button>
            </form>
            <div className="workspace">
              <aside>
                <div className="filter-heading">
                  <h2>Refine your search</h2>
                  <button className="link" onClick={clear}>
                    Reset
                  </button>
                </div>
                <label>
                  Location
                  <select
                    value={filters.location}
                    onChange={(e) => change("location", e.target.value)}
                  >
                    <option value="">All locations</option>
                    {locations.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Role
                  <select
                    value={filters.role}
                    onChange={(e) => change("role", e.target.value)}
                  >
                    <option value="">All roles</option>
                    {roles.map((x) => (
                      <option key={x} value={x}>
                        {label(x)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Work mode
                  <select
                    value={filters.work_mode}
                    onChange={(e) => change("work_mode", e.target.value)}
                  >
                    <option value="">Any work mode</option>
                    <option value="onsite">On-site</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="remote">Remote</option>
                  </select>
                </label>
                <label>
                  Maximum duration
                  <select
                    value={filters.max_duration}
                    onChange={(e) => change("max_duration", e.target.value)}
                  >
                    <option value="">Any duration</option>
                    <option value="2">2 months</option>
                    <option value="3">3 months</option>
                    <option value="6">6 months</option>
                  </select>
                </label>
                <label>
                  Minimum monthly stipend
                  <select
                    value={filters.min_stipend}
                    onChange={(e) => change("min_stipend", e.target.value)}
                  >
                    <option value="">Any stipend</option>
                    <option value="10000">₹10,000</option>
                    <option value="15000">₹15,000</option>
                    <option value="20000">₹20,000</option>
                  </select>
                </label>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={filters.include_unknown}
                    onChange={(e) =>
                      change("include_unknown", e.target.checked)
                    }
                  />
                  Include missing pay or duration
                </label>
                <p className="help">
                  Applies when those filters are selected. Missing information
                  is never a confirmed match.
                </p>
                <div className="note">
                  <strong>Keyword search, explained</strong>
                  <p>
                    Results use the words in each listing. Personalised matching
                    and semantic search come in later stages.
                  </p>
                </div>
              </aside>
              <section className="results" aria-label="Search results">
                <div className="result-heading">
                  <div>
                    <h2>
                      {submitted
                        ? `Results for “${submitted}”`
                        : "Explore opportunities"}
                    </h2>
                    <p aria-live="polite">
                      {busy
                        ? "Searching locally…"
                        : error
                          ? "Unable to load results"
                          : `${total} fictional internships · keyword baseline`}
                    </p>
                  </div>
                  <span className="pill">
                    {submitted ? "Keyword relevance" : "Title A–Z"}
                  </span>
                </div>
                {error ? (
                  <div className="empty" role="alert">
                    <h3>Couldn’t reach local search</h3>
                    <p>{error}</p>
                    <button onClick={() => setRetry((x) => x + 1)}>
                      Try again
                    </button>
                  </div>
                ) : busy ? (
                  <div className="empty" role="status">
                    Loading opportunities…
                  </div>
                ) : jobs.length === 0 ? (
                  <div className="empty">
                    <span className="empty-icon">⌕</span>
                    <h3>No opportunities with these filters</h3>
                    <p>
                      Try a broader search or adjust your filters. We haven’t
                      changed them for you.
                    </p>
                    <button onClick={clear}>Clear search and filters</button>
                  </div>
                ) : (
                  <div className="cards">
                    {jobs.map((job) => (
                      <article className="card" key={job.id}>
                        <div className="card-top">
                          <div className="company-icon" aria-hidden="true">
                            {job.company
                              .split(" ")
                              .map((x) => x[0])
                              .slice(0, 2)
                              .join("")}
                          </div>
                          <div>
                            <p className="company">{job.company}</p>
                            <h3>
                              <button
                                className="job-title"
                                onClick={() => setSelected(job)}
                              >
                                {job.title}
                              </button>
                            </h3>
                          </div>
                          <span className="fixture-badge">Demo</span>
                        </div>
                        <p className="meta">
                          {job.location} <span>·</span> {label(job.work_mode)}{" "}
                          <span>·</span>{" "}
                          {job.duration_months
                            ? `${job.duration_months} months`
                            : "Duration not stated"}
                        </p>
                        <p className="description">{job.description}</p>
                        <div className="tags">
                          {job.skills.map((skill) => (
                            <span key={skill}>{skill}</span>
                          ))}
                        </div>
                        <div className="card-bottom">
                          <strong>{money(job.stipend_monthly_inr)}</strong>
                          <button
                            className="link"
                            onClick={() => setSelected(job)}
                          >
                            View details ↗
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
                {!busy && !error && total > 6 && (
                  <div className="pagination">
                    <button
                      disabled={page === 1}
                      onClick={() => setPage((p) => p - 1)}
                    >
                      ← Previous
                    </button>
                    <span>
                      Page {page} of {Math.ceil(total / 6)}
                    </span>
                    <button
                      disabled={page * 6 >= total}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next →
                    </button>
                  </div>
                )}
              </section>
            </div>
          </>
        ) : (
          <section className="profile">
            <p className="eyebrow">YOUR STARTING POINT</p>
            <h1>
              A little about you<span>.</span>
            </h1>
            <p>
              This local draft stays in your browser. It does not affect ranking
              yet; profile-based matching is Stage 3.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                try {
                  localStorage.setItem(
                    "khojra-profile-draft",
                    JSON.stringify(profile),
                  );
                  setNotice("Draft saved in this browser.");
                } catch {
                  setNotice("Browser storage is unavailable. Draft not saved.");
                }
              }}
            >
              <label>
                Skills
                <input
                  value={profile.skills}
                  onChange={(e) =>
                    setProfile({ ...profile, skills: e.target.value })
                  }
                  placeholder="Python, SQL, FastAPI"
                  maxLength={300}
                />
              </label>
              <label>
                Graduation year
                <input
                  type="number"
                  min={2020}
                  max={2040}
                  value={profile.graduation}
                  onChange={(e) =>
                    setProfile({ ...profile, graduation: e.target.value })
                  }
                />
              </label>
              <label>
                Preferred roles
                <input
                  value={profile.roles}
                  onChange={(e) =>
                    setProfile({ ...profile, roles: e.target.value })
                  }
                  placeholder="Backend, data engineering"
                  maxLength={200}
                />
              </label>
              <label>
                Preferred locations
                <input
                  value={profile.locations}
                  onChange={(e) =>
                    setProfile({ ...profile, locations: e.target.value })
                  }
                  placeholder="Bengaluru, Pune"
                  maxLength={200}
                />
              </label>
              <div className="profile-actions">
                <button className="primary">Save local draft</button>
                <button
                  type="button"
                  onClick={() => {
                    localStorage.removeItem("khojra-profile-draft");
                    setProfile(emptyProfile);
                    setNotice("Draft cleared.");
                  }}
                >
                  Clear draft
                </button>
              </div>
              <p role="status">{notice}</p>
            </form>
          </section>
        )}
        <footer>
          <span>khojra · Built for the beginning.</span>
          <span>Stage 2 / Offline keyword search</span>
        </footer>
      </main>
      <dialog
        ref={dialog}
        onCancel={() => setSelected(null)}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <>
            <div className="dialog-top">
              <span className="pill">Fictional listing</span>
              <button
                aria-label="Close job details"
                onClick={() => dialog.current?.close()}
              >
                ✕
              </button>
            </div>
            <p className="company">{selected.company}</p>
            <h2>{selected.title}</h2>
            <p className="meta">
              {selected.location} · {label(selected.work_mode)}
            </p>
            <p>{selected.description}</p>
            <div className="tags">
              {selected.skills.map((x) => (
                <span key={x}>{x}</span>
              ))}
            </div>
            <dl>
              <dt>Monthly stipend</dt>
              <dd>{money(selected.stipend_monthly_inr)}</dd>
              <dt>Duration</dt>
              <dd>
                {selected.duration_months
                  ? `${selected.duration_months} months`
                  : "Not stated"}
              </dd>
              <dt>Country eligibility</dt>
              <dd>{selected.eligible_countries?.join(", ") || "Not stated"}</dd>
              <dt>Graduation years</dt>
              <dd>{selected.graduation_years?.join(", ") || "Not stated"}</dd>
            </dl>
            <div className="note">
              Synthetic fixture, not a real opening. Country and graduation
              details are shown for inspection; automatic eligibility matching
              is Stage 3.
            </div>
            <p className="help">
              Source: local synthetic fixtures. Imported{" "}
              {new Date(selected.imported_at).toLocaleDateString("en-IN")}.
            </p>
          </>
        )}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
