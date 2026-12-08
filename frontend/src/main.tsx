import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ApiError, request } from "./api";
import { JobCard, JobDialog, type SelectedJob } from "./JobViews";
import { ProfileEditor } from "./ProfileEditor";
import {
  type BaselineFilters,
  type Job,
  type Match,
  type PageResponse,
  type Profile,
  emptyFilters,
  formatLabel,
} from "./types";
import "./style.css";

type View = "discover" | "saved" | "profile";
type Mode = "matches" | "keywords";
type RetrievalMethod = "keyword" | "semantic" | "hybrid";
type Facets = { locations: string[]; roles: string[] };

function App() {
  const [view, setView] = useState<View>("discover");
  const [mode, setMode] = useState<Mode>("matches");
  const [retrieval, setRetrieval] = useState<RetrievalMethod>("keyword");
  const [query, setQuery] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [searchMessage, setSearchMessage] = useState("");
  const [filters, setFilters] = useState<BaselineFilters>(emptyFilters);
  const [strict, setStrict] = useState(false);
  const [page, setPage] = useState(1);
  const [ready, setReady] = useState(false);
  const [startupError, setStartupError] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [facets, setFacets] = useState<Facets>({ locations: [], roles: [] });
  const [baselineJobs, setBaselineJobs] = useState<Job[]>([]);
  const [matchRows, setMatchRows] = useState<Match[]>([]);
  const [savedJobs, setSavedJobs] = useState<Job[]>([]);
  const [savedBusy, setSavedBusy] = useState(false);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [total, setTotal] = useState(0);
  const [syntheticOnly, setSyntheticOnly] = useState(true);
  const [hasLiveRecords, setHasLiveRecords] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [savedError, setSavedError] = useState("");
  const [actionError, setActionError] = useState("");
  const [sessionMessage, setSessionMessage] = useState("");
  const [selected, setSelected] = useState<SelectedJob | null>(null);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [savedRefresh, setSavedRefresh] = useState(0);
  const recoveringSession = useRef(false);

  async function recoverSession() {
    if (recoveringSession.current) return;
    recoveringSession.current = true;
    setReady(false);
    setProfile(null);
    setSavedJobs([]);
    setSavedIds(new Set());
    setMatchRows([]);
    setBaselineJobs([]);
    setTotal(0);
    setError("");
    setSavedError("");
    setActionError("");
    setSessionMessage("");
    setSelected(null);
    try {
      await request("/api/session", { method: "POST" });
      const [nextProfile, nextSaved] = await Promise.all([
        request<Profile>("/api/profile"),
        request<{ items: Job[] }>("/api/saved-jobs"),
      ]);
      setProfile(nextProfile);
      setSavedJobs(nextSaved.items);
      setSavedIds(new Set(nextSaved.items.map((job) => job.id)));
      setMode("matches");
      setRetrieval("keyword");
      setQuery("");
      setSubmitted("");
      setSearchMessage("");
      setFilters(emptyFilters);
      setStrict(false);
      setPage(1);
      setSessionMessage(
        "Your previous local demo session ended. A fresh session started with an empty profile and saved list.",
      );
      setReady(true);
    } catch {
      setStartupError(
        "The local session ended and a fresh demo could not start. Try again when the backend is available.",
      );
    } finally {
      recoveringSession.current = false;
    }
  }

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      try {
        await request<{ mode: string }>("/api/session", { method: "POST" });
        const [nextProfile, saves, nextFacets, health] = await Promise.all([
          request<Profile>("/api/profile"),
          request<{ items: Job[] }>("/api/saved-jobs"),
          request<Facets>("/api/facets"),
          request<{ mode: string }>("/api/health"),
        ]);
        if (!active) return;
        setProfile(nextProfile);
        setSavedJobs(saves.items);
        setSavedIds(new Set(saves.items.map((job) => job.id)));
        setFacets(nextFacets);
        setHasLiveRecords(health.mode === "stored-offline");
        setReady(true);
      } catch (failure) {
        if (active)
          setStartupError(
            failure instanceof Error
              ? failure.message
              : "Could not start the local demo.",
          );
      }
    }
    bootstrap();
    return () => {
      active = false;
    };
  }, [refresh]);

  useEffect(() => {
    if (!ready || view !== "discover") return;
    const controller = new AbortController();
    setBusy(true);
    setError("");
    const params = new URLSearchParams({
      q: submitted,
      page: String(page),
      page_size: "6",
    });
    let endpoint = "/api/matches";
    if (mode === "matches") {
      params.set("strict", String(strict));
      params.set("retrieval", retrieval);
    } else {
      endpoint = "/api/search";
      params.set("include_unknown", String(filters.include_unknown));
      for (const [key, value] of Object.entries(filters)) {
        if (typeof value === "string" && value) params.set(key, value);
      }
    }
    request<PageResponse<Job | Match>>(`${endpoint}?${params}`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (controller.signal.aborted) return;
        if (mode === "matches") {
          setMatchRows(data.items as Match[]);
          setBaselineJobs([]);
        } else {
          setBaselineJobs(data.items as Job[]);
          setMatchRows([]);
        }
        setTotal(data.total);
        setSyntheticOnly(data.synthetic);
      })
      .catch((failure) => {
        if (controller.signal.aborted) return;
        if (failure instanceof ApiError && failure.status === 401) {
          void recoverSession();
          return;
        }
        setError(
          failure instanceof Error ? failure.message : "Search is unavailable.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, [ready, view, mode, retrieval, submitted, filters, strict, page, refresh]);

  useEffect(() => {
    if (!ready || view !== "saved") return;
    let active = true;
    setSavedBusy(true);
    setSavedError("");
    request<{ items: Job[] }>("/api/saved-jobs")
      .then((data) => {
        if (!active) return;
        setSavedJobs(data.items);
        setSavedIds(new Set(data.items.map((job) => job.id)));
      })
      .catch((failure) => {
        if (active && failure instanceof ApiError && failure.status === 401) {
          void recoverSession();
        } else if (active)
          setSavedError(
            failure instanceof Error
              ? failure.message
              : "Could not load saved jobs.",
          );
      })
      .finally(() => {
        if (active) setSavedBusy(false);
      });
    return () => {
      active = false;
    };
  }, [ready, view, savedRefresh]);

  function changeFilter<K extends keyof BaselineFilters>(
    key: K,
    value: BaselineFilters[K],
  ) {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  }
  function selectMode(next: Mode) {
    setMode(next);
    setPage(1);
  }
  function clear() {
    setQuery("");
    setSubmitted("");
    setRetrieval("keyword");
    setSearchMessage("");
    setFilters(emptyFilters);
    setStrict(false);
    setPage(1);
  }
  async function saveProfile(next: Profile) {
    try {
      const updated = await request<Profile>("/api/profile", {
        method: "PUT",
        body: JSON.stringify(next),
      });
      setProfile(updated);
      setPage(1);
      setRefresh((value) => value + 1);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401)
        void recoverSession();
      throw failure;
    }
  }
  async function resetDemo() {
    await request("/api/session", { method: "DELETE" });
    try {
      try {
        localStorage.removeItem("khojra-profile-draft");
      } catch {
        // Browser storage is separate from the server's anonymous session.
      }
      await request("/api/session", { method: "POST" });
      const [nextProfile, nextSaved] = await Promise.all([
        request<Profile>("/api/profile"),
        request<{ items: Job[] }>("/api/saved-jobs"),
      ]);
      setProfile(nextProfile);
      setSavedJobs(nextSaved.items);
      setSavedIds(new Set(nextSaved.items.map((job) => job.id)));
      setMode("matches");
      setRetrieval("keyword");
      setQuery("");
      setSubmitted("");
      setSearchMessage("");
      setFilters(emptyFilters);
      setStrict(false);
      setPage(1);
      setSelected(null);
      setError("");
      setSavedError("");
      setActionError("");
      setSessionMessage("");
    } catch (failure) {
      setReady(false);
      setProfile(null);
      setStartupError(
        "The old demo data was deleted, but a fresh session could not start. Try again to create a new local demo.",
      );
      throw failure;
    }
  }
  async function toggleSaved(jobId: string) {
    if (savingId) return;
    const wasSaved = savedIds.has(jobId);
    setSavingId(jobId);
    try {
      await request(`/api/saved-jobs/${encodeURIComponent(jobId)}`, {
        method: wasSaved ? "DELETE" : "PUT",
      });
      setSavedIds((current) => {
        const next = new Set(current);
        if (wasSaved) next.delete(jobId);
        else next.add(jobId);
        return next;
      });
      setSavedRefresh((value) => value + 1);
      setActionError("");
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        void recoverSession();
        return;
      }
      setActionError(
        failure instanceof Error
          ? failure.message
          : "Could not update saved jobs.",
      );
    } finally {
      setSavingId(null);
    }
  }
  const hasPreferences = Boolean(
    profile &&
    (profile.skills.length ||
      profile.preferred_roles.length ||
      profile.preferred_locations.length ||
      profile.preferred_work_modes.length ||
      profile.max_duration_months !== null ||
      profile.min_stipend_monthly_inr !== null),
  );
  const rows =
    mode === "matches"
      ? matchRows.map((match) => ({ job: match.job, match }))
      : baselineJobs.map((job) => ({ job, match: undefined }));

  return (
    <>
      <header>
        <a
          className="brand"
          href="#"
          onClick={(event) => {
            event.preventDefault();
            setView("discover");
          }}
        >
          <span className="brandmark">k</span>khojra
          <span className="stage">LOCAL PREVIEW</span>
        </a>
        <nav aria-label="Main navigation">
          <button
            className={view === "discover" ? "active" : ""}
            onClick={() => setView("discover")}
          >
            Discover
          </button>
          <button
            className={view === "saved" ? "active" : ""}
            onClick={() => setView("saved")}
          >
            Saved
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
          Offline browsing
        </span>
      </header>
      <main>
        <div className="demo">
          <strong>
            {hasLiveRecords ? "Stored source listings" : "Synthetic data only"}
          </strong>
          <span>
            {hasLiveRecords
              ? "Imported listings may be stale or incomplete; verify the source before applying. Browsing does not call the jobs API. Fictional examples remain marked Demo."
              : "Fictional opportunities for testing. No real applications or jobs API calls. Profile and saved jobs use an anonymous local demo session."}
          </span>
        </div>
        {sessionMessage && (
          <div className="session-notice" role="status">
            <span>{sessionMessage}</span>
            <button onClick={() => setSessionMessage("")}>Dismiss</button>
          </div>
        )}
        {actionError && (
          <div className="error-banner action-error" role="alert">
            <span>Couldn’t update saved jobs: {actionError}</span>
            <button onClick={() => setActionError("")}>Dismiss</button>
          </div>
        )}
        {startupError ? (
          <section className="empty startup" role="alert">
            <h2>Couldn’t start the local demo</h2>
            <p>{startupError}</p>
            <p>Check that the backend and local database are running.</p>
            <button onClick={() => window.location.reload()}>Try again</button>
          </section>
        ) : !ready || !profile ? (
          <section className="empty startup" role="status">
            Loading local demo…
          </section>
        ) : view === "profile" ? (
          <ProfileEditor
            profile={profile}
            onSave={saveProfile}
            onReset={resetDemo}
            onDiscover={() => {
              setMode("matches");
              setView("discover");
            }}
          />
        ) : view === "saved" ? (
          <section className="saved-page">
            <p className="eyebrow">KEEP TRACK OF WHAT MATTERS</p>
            <h1>
              Saved opportunities<span>.</span>
            </h1>
            <p>These jobs are saved to your local demo session.</p>
            {savedError ? (
              <div role="alert" className="error-banner">
                <p>{savedError}</p>
                <button onClick={() => setSavedRefresh((value) => value + 1)}>
                  Try again
                </button>
              </div>
            ) : savedBusy ? (
              <div className="empty" role="status">
                Loading saved jobs…
              </div>
            ) : savedJobs.length ? (
              <div className="cards saved-list">
                {savedJobs.map((job) => (
                  <JobCard
                    key={job.id}
                    job={job}
                    saved={savedIds.has(job.id)}
                    saving={savingId === job.id}
                    onOpen={() => setSelected({ job })}
                    onSave={() => toggleSaved(job.id)}
                  />
                ))}
              </div>
            ) : (
              <div className="empty">
                <h2>No saved jobs yet</h2>
                <p>Save an opportunity from search to find it here again.</p>
                <button onClick={() => setView("discover")}>
                  Explore internships
                </button>
              </div>
            )}
          </section>
        ) : (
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
            <div className="mode-switch" role="group" aria-label="Search mode">
              <button
                className={mode === "matches" ? "active" : ""}
                aria-pressed={mode === "matches"}
                onClick={() => selectMode("matches")}
              >
                Matches for you
              </button>
              <button
                className={mode === "keywords" ? "active" : ""}
                aria-pressed={mode === "keywords"}
                onClick={() => selectMode("keywords")}
              >
                Raw keyword baseline
              </button>
            </div>
            <form
              className="searchbar"
              onSubmit={(event) => {
                event.preventDefault();
                if (
                  mode === "matches" &&
                  retrieval !== "keyword" &&
                  !query.trim()
                ) {
                  setSearchMessage(
                    "Enter a search query for semantic or hybrid retrieval.",
                  );
                  return;
                }
                setSearchMessage("");
                setSubmitted(query.trim());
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
                onChange={(event) => setQuery(event.target.value)}
                maxLength={200}
                placeholder="Try Python, backend or data engineering"
              />
              <button className="primary">Search internships ↗</button>
            </form>
            {searchMessage && (
              <p className="form-message" role="alert">
                {searchMessage}
              </p>
            )}
            <div className="workspace">
              {mode === "keywords" ? (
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
                      onChange={(event) =>
                        changeFilter("location", event.target.value)
                      }
                    >
                      <option value="">All locations</option>
                      {facets.locations.map((location) => (
                        <option key={location}>{location}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Role
                    <select
                      value={filters.role}
                      onChange={(event) =>
                        changeFilter("role", event.target.value)
                      }
                    >
                      <option value="">All roles</option>
                      {facets.roles.map((role) => (
                        <option key={role} value={role}>
                          {formatLabel(role)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Work mode
                    <select
                      value={filters.work_mode}
                      onChange={(event) =>
                        changeFilter("work_mode", event.target.value)
                      }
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
                      onChange={(event) =>
                        changeFilter("max_duration", event.target.value)
                      }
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
                      onChange={(event) =>
                        changeFilter("min_stipend", event.target.value)
                      }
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
                      onChange={(event) =>
                        changeFilter("include_unknown", event.target.checked)
                      }
                    />
                    Include missing pay or duration
                  </label>
                  <p className="help">
                    Missing information is never a confirmed match.
                  </p>
                  <div className="note">
                    <strong>Keyword baseline</strong>
                    <p>
                      Results use listing words and explicit filters. This view
                      does not use your saved profile.
                    </p>
                  </div>
                </aside>
              ) : (
                <aside>
                  <div className="filter-heading">
                    <h2>Your match settings</h2>
                  </div>
                  <div className="retrieval-settings">
                    <p className="field-label">Retrieval method</p>
                    <div
                      className="retrieval-switch"
                      role="group"
                      aria-label="Retrieval method"
                    >
                      {(
                        ["keyword", "semantic", "hybrid"] as RetrievalMethod[]
                      ).map((method) => (
                        <button
                          key={method}
                          className={retrieval === method ? "active" : ""}
                          aria-pressed={retrieval === method}
                          disabled={method !== "keyword" && !submitted.trim()}
                          onClick={() => {
                            setRetrieval(method);
                            setPage(1);
                          }}
                        >
                          {formatLabel(method)}
                        </button>
                      ))}
                    </div>
                    <p className="help">
                      {!submitted.trim()
                        ? "Search first to enable semantic and hybrid retrieval."
                        : retrieval === "keyword"
                          ? "Keyword uses listing words. Choose another method to compare on this same query."
                          : retrieval === "semantic"
                            ? "Semantic retrieval uses meaning-based similarity, not proof of skills or eligibility."
                            : "Hybrid combines keyword and semantic ranks; it does not verify job requirements."}
                    </p>
                  </div>
                  {hasPreferences ? (
                    <>
                      <p className="profile-summary">
                        {profile.skills.length
                          ? profile.skills.join(", ")
                          : "No skills added yet"}
                      </p>
                      <dl className="match-summary">
                        <div>
                          <dt>Roles</dt>
                          <dd>{profile.preferred_roles.join(", ") || "Any"}</dd>
                        </div>
                        <div>
                          <dt>Locations</dt>
                          <dd>
                            {profile.preferred_locations.join(", ") || "Any"}
                          </dd>
                        </div>
                        <div>
                          <dt>Work mode</dt>
                          <dd>
                            {profile.preferred_work_modes
                              .map(formatLabel)
                              .join(", ") || "Any"}
                          </dd>
                        </div>
                      </dl>
                    </>
                  ) : (
                    <p className="help">
                      Add skills and preferences to make ranking personal.
                    </p>
                  )}
                  <button
                    className="secondary-wide"
                    onClick={() => setView("profile")}
                  >
                    Edit profile ↗
                  </button>
                  <label className="check strict-toggle">
                    <input
                      type="checkbox"
                      checked={strict}
                      onChange={(event) => {
                        setStrict(event.target.checked);
                        setPage(1);
                      }}
                    />
                    Only confirmed eligibility
                  </label>
                  <p className="help">
                    Hide listings with any unknown eligibility, including
                    country, graduation and listing status.
                  </p>
                  <div className="note">
                    <strong>How ranking works</strong>
                    <p>
                      {retrieval === "keyword"
                        ? "Keyword relevance"
                        : retrieval === "semantic"
                          ? "Semantic similarity"
                          : "Combined retrieval"}{" "}
                      and your saved preferences order jobs without confirmed
                      conflicts. Points are relative within this method, never
                      hiring odds.
                    </p>
                  </div>
                </aside>
              )}
              <section className="results" aria-label="Search results">
                <div className="result-heading">
                  <div>
                    <h2>
                      {submitted
                        ? `Results for “${submitted}”`
                        : mode === "matches"
                          ? "Your matches"
                          : "Explore opportunities"}
                    </h2>
                    <p aria-live="polite">
                      {busy
                        ? "Searching locally…"
                        : error
                          ? "Unable to load results"
                          : `${total} ${syntheticOnly ? "fictional" : "stored"} ${mode === "matches" ? "matches" : "internships"} · ${mode === "matches" ? `${retrieval} retrieval + profile ranking` : "raw keyword baseline"}`}
                    </p>
                  </div>
                  <span className="pill">
                    {mode === "matches"
                      ? `${formatLabel(retrieval)} ranking`
                      : submitted
                        ? "Keyword relevance"
                        : "Title A–Z"}
                  </span>
                </div>
                {error ? (
                  <div className="empty" role="alert">
                    <h3>Couldn’t load results</h3>
                    <p>{error}</p>
                    <button onClick={() => setRefresh((value) => value + 1)}>
                      Try again
                    </button>
                  </div>
                ) : busy ? (
                  <div className="empty" role="status">
                    Loading opportunities…
                  </div>
                ) : !rows.length ? (
                  <div className="empty">
                    <span className="empty-icon">⌕</span>
                    <h3>No opportunities with these settings</h3>
                    <p>
                      Try a broader search or change your settings. We haven’t
                      changed them for you.
                    </p>
                    {mode === "matches" ? (
                      <button onClick={() => setView("profile")}>
                        Edit profile
                      </button>
                    ) : (
                      <button onClick={clear}>Clear search and filters</button>
                    )}
                  </div>
                ) : (
                  <div className="cards">
                    {rows.map(({ job, match }, index) => (
                      <JobCard
                        key={job.id}
                        job={job}
                        match={match}
                        rank={match ? (page - 1) * 6 + index + 1 : undefined}
                        saved={savedIds.has(job.id)}
                        saving={savingId === job.id}
                        onOpen={() =>
                          setSelected({
                            job,
                            match,
                            retrieval: match ? retrieval : undefined,
                          })
                        }
                        onSave={() => toggleSaved(job.id)}
                      />
                    ))}
                  </div>
                )}
                {!busy && !error && total > 6 && (
                  <div className="pagination">
                    <button
                      disabled={page === 1}
                      onClick={() => setPage((value) => value - 1)}
                    >
                      ← Previous
                    </button>
                    <span>
                      Page {page} of {Math.ceil(total / 6)}
                    </span>
                    <button
                      disabled={page * 6 >= total}
                      onClick={() => setPage((value) => value + 1)}
                    >
                      Next →
                    </button>
                  </div>
                )}
              </section>
            </div>
          </>
        )}
        <footer>
          <span>khojra · Built for the beginning.</span>
          <span>Offline internship search</span>
        </footer>
      </main>
      <JobDialog
        selected={selected}
        saved={selected ? savedIds.has(selected.job.id) : false}
        saving={selected ? savingId === selected.job.id : false}
        onClose={() => setSelected(null)}
        onSave={() => {
          if (selected) toggleSaved(selected.job.id);
        }}
      />
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
