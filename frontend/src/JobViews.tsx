import { useEffect, useRef } from "react";
import { type Job, type Match, formatLabel, formatMoney } from "./types";

export type SelectedJob = {
  job: Job;
  match?: Match;
  retrieval?: "keyword" | "semantic" | "hybrid";
};

function statusText(job: Job) {
  if (job.status === "closed") return "Closed listing";
  if (job.status === "stale" || job.status === "unknown")
    return "Listing status unverified";
  return null;
}

export function JobCard({
  job,
  match,
  rank,
  saved,
  saving,
  onOpen,
  onSave,
}: {
  job: Job;
  match?: Match;
  rank?: number;
  saved: boolean;
  saving: boolean;
  onOpen: () => void;
  onSave: () => void;
}) {
  const status = statusText(job);
  return (
    <article className="card">
      <div className="card-top">
        <div className="company-icon" aria-hidden="true">
          {job.company
            .split(" ")
            .map((part) => part[0])
            .slice(0, 2)
            .join("")}
        </div>
        <div className="card-heading">
          <p className="company">{job.company}</p>
          <h3>
            <button className="job-title" onClick={onOpen}>
              {job.title}
            </button>
          </h3>
        </div>
        {job.synthetic && <span className="fixture-badge">Demo</span>}
      </div>
      <p className="meta">
        {job.location} <span>·</span> {formatLabel(job.work_mode)}{" "}
        <span>·</span>{" "}
        {job.duration_months
          ? `${job.duration_months} months`
          : "Duration not stated"}
      </p>
      <div className="card-statuses">
        {match && (
          <span className={`status-chip ${match.eligibility.status}`}>
            {match.eligibility.status === "compatible"
              ? "Known requirements fit"
              : "Details need checking"}
          </span>
        )}
        {status && <span className="status-chip warning">{status}</span>}
        {rank && <span className="status-chip muted">Match rank {rank}</span>}
      </div>
      <p className="description">{job.description}</p>
      {match && match.reasons.length > 0 && (
        <ul className="reason-preview">
          {match.reasons.slice(0, 2).map((reason, index) => (
            <li key={`${reason.kind}-${index}`} className={reason.kind}>
              {reason.text}
            </li>
          ))}
        </ul>
      )}
      <div className="tags">
        {job.skills.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
      <div className="card-bottom">
        <strong>{formatMoney(job.stipend_monthly_inr)}</strong>
        <div className="card-actions">
          <button
            className="link"
            onClick={onSave}
            disabled={saving}
            aria-pressed={saved}
            aria-label={`${saved ? "Remove saved" : "Save"} ${job.title}`}
          >
            {saving ? "Saving…" : saved ? "Saved ★" : "Save ☆"}
          </button>
          <button className="link" onClick={onOpen}>
            View details ↗
          </button>
        </div>
      </div>
    </article>
  );
}

export function JobDialog({
  selected,
  saved,
  saving,
  onClose,
  onSave,
}: {
  selected: SelectedJob | null;
  saved: boolean;
  saving: boolean;
  onClose: () => void;
  onSave: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (selected && !dialog.current?.open) dialog.current?.showModal();
    if (!selected && dialog.current?.open) dialog.current.close();
  }, [selected]);
  const job = selected?.job;
  const match = selected?.match;
  return (
    <dialog ref={dialog} onClose={onClose} onCancel={onClose}>
      {job && (
        <>
          <div className="dialog-top">
            <span className="pill">
              {job.synthetic ? "Fictional listing" : "Job listing"}
            </span>
            <button
              aria-label="Close job details"
              onClick={() => dialog.current?.close()}
            >
              ✕
            </button>
          </div>
          <p className="company">{job.company}</p>
          <h2>{job.title}</h2>
          <p className="meta">
            {job.location} · {formatLabel(job.work_mode)}
          </p>
          {statusText(job) && (
            <p className="status-chip warning">
              {statusText(job)}. Verify before applying.
            </p>
          )}
          <p>{job.description}</p>
          <div className="tags">
            {job.skills.map((skill) => (
              <span key={skill}>{skill}</span>
            ))}
          </div>
          {match && (
            <>
              <section className="detail-section">
                <h3>Why it appears here</h3>
                <p className="help">
                  {selected?.retrieval &&
                    `${formatLabel(selected.retrieval)} retrieval. `}
                  Ranking points are relative within this method.
                  {selected?.retrieval !== "keyword" &&
                    selected?.retrieval &&
                    " Semantic similarity does not prove skills or eligibility."}{" "}
                  These are not your chances of getting hired.
                </p>
                <p className="rank-points">
                  {match.ranking.score.toFixed(2)} relative ranking points
                </p>
                <ul className="reason-detail">
                  {match.reasons.map((reason, index) => (
                    <li key={`${reason.kind}-${index}`} className={reason.kind}>
                      <span>{reason.text}</span>
                      <small>
                        Evidence: {formatLabel(reason.evidence_field)}
                      </small>
                    </li>
                  ))}
                </ul>
                <details>
                  <summary>Ranking components</summary>
                  <dl className="score-components">
                    {Object.entries(match.ranking.components).map(
                      ([name, value]) => (
                        <div key={name}>
                          <dt>{formatLabel(name)}</dt>
                          <dd>{value.toFixed(2)}</dd>
                        </div>
                      ),
                    )}
                  </dl>
                </details>
              </section>
              <section className="detail-section">
                <h3>Eligibility checks</h3>
                <ul className="check-list">
                  {match.eligibility.checks.map((check, index) => (
                    <li key={`${check.field}-${index}`}>
                      <span className={`status-chip ${check.status}`}>
                        {formatLabel(check.status)}
                      </span>
                      <span>{check.reason}</span>
                    </li>
                  ))}
                </ul>
              </section>
            </>
          )}
          <dl className="job-facts">
            <div>
              <dt>Monthly stipend</dt>
              <dd>{formatMoney(job.stipend_monthly_inr)}</dd>
            </div>
            <div>
              <dt>Duration</dt>
              <dd>
                {job.duration_months
                  ? `${job.duration_months} months`
                  : "Not stated"}
              </dd>
            </div>
            <div>
              <dt>Country eligibility</dt>
              <dd>{job.eligible_countries?.join(", ") || "Not stated"}</dd>
            </div>
            <div>
              <dt>Graduation years</dt>
              <dd>{job.graduation_years?.join(", ") || "Not stated"}</dd>
            </div>
          </dl>
          <div className="dialog-actions">
            <button
              className="primary"
              onClick={onSave}
              disabled={saving}
              aria-pressed={saved}
            >
              {saving ? "Saving…" : saved ? "Remove saved job" : "Save job"}
            </button>
            {!job.synthetic && job.url && (
              <a href={job.url} target="_blank" rel="noopener noreferrer">
                Open application link ↗
              </a>
            )}
          </div>
          <p className="help">
            {job.synthetic ? (
              <>
                Source: fictional local fixture. No real application link.
                Imported {new Date(job.imported_at).toLocaleDateString("en-IN")}
                .
              </>
            ) : (
              <>
                Source:{" "}
                {job.source_publisher || job.source_provider || "JSearch"}.{" "}
                Observed{" "}
                {new Date(
                  job.observed_at || job.imported_at,
                ).toLocaleDateString("en-IN")}
                .
                {job.posted_at &&
                  ` Posted ${new Date(job.posted_at).toLocaleDateString("en-IN")}.`}{" "}
                Verify the listing before applying.
              </>
            )}
          </p>
        </>
      )}
    </dialog>
  );
}
