"use client";

import { useState } from "react";
import { useAuth } from "@/context/AuthContext";
import {
  getOrCreateVoterId,
  reportCommunityThread,
  reportThreadComment,
  type ThreadReportReason,
} from "@/lib/api";

const REASONS: { value: ThreadReportReason; label: string }[] = [
  { value: "spam", label: "Spam or advertising" },
  { value: "scam", label: "Scam or misleading deal" },
  { value: "abusive", label: "Abusive or hateful content" },
  { value: "illegal", label: "Illegal or unsafe content" },
  { value: "personal_info", label: "Personal information" },
  { value: "other", label: "Other" },
];

export default function ReportThreadControl({
  threadId,
  commentId,
  compact = false,
}: {
  threadId: string;
  commentId?: string;
  compact?: boolean;
}) {
  const { idToken } = useAuth();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<ThreadReportReason>("spam");
  const [details, setDetails] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const payload = {
        reason,
        details: details.trim() || undefined,
        voter_id: idToken ? undefined : getOrCreateVoterId(),
      };
      if (commentId) {
        await reportThreadComment(idToken, threadId, commentId, payload);
      } else {
        await reportCommunityThread(idToken, threadId, payload);
      }
      setSuccess(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send the report");
    } finally {
      setSubmitting(false);
    }
  }

  function close() {
    if (submitting) return;
    setOpen(false);
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setSuccess(false);
          setError("");
          setOpen(true);
        }}
        className={
          compact
            ? "text-xs font-medium text-zinc-400 hover:text-red-500 hover:underline"
            : "text-xs font-medium text-zinc-500 hover:text-red-500 hover:underline dark:text-zinc-400"
        }
      >
        Report
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-label={commentId ? "Report comment" : "Report thread"}
          onClick={(e) => {
            if (e.target === e.currentTarget) close();
          }}
        >
          <div className="w-full max-w-md rounded-2xl border border-zinc-200 bg-white p-6 shadow-xl dark:border-zinc-800 dark:bg-zinc-900">
            {success ? (
              <div>
                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">Report sent</h2>
                <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
                  Thanks — moderators will review this {commentId ? "comment" : "thread"}.
                </p>
                <button
                  type="button"
                  onClick={close}
                  className="mt-5 rounded-lg bg-zinc-900 px-4 py-2 text-sm font-bold text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-900 dark:hover:bg-zinc-200"
                >
                  Close
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit}>
                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">
                  Report {commentId ? "comment" : "thread"}
                </h2>
                <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
                  Tell moderators what is wrong with this content. Do not include passwords,
                  payment details, or other sensitive information.
                </p>

                {error && (
                  <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
                    {error}
                  </div>
                )}

                <label className="mt-4 block text-sm font-medium text-zinc-700 dark:text-zinc-300">
                  Reason
                  <select
                    value={reason}
                    onChange={(e) => setReason(e.target.value as ThreadReportReason)}
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-zinc-900 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-50"
                  >
                    {REASONS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="mt-4 block text-sm font-medium text-zinc-700 dark:text-zinc-300">
                  Details (optional)
                  <textarea
                    value={details}
                    onChange={(e) => setDetails(e.target.value)}
                    rows={4}
                    maxLength={2000}
                    placeholder="Add context that helps moderators review this report."
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-zinc-900 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-50"
                  />
                </label>

                <div className="mt-5 flex gap-3">
                  <button
                    type="submit"
                    disabled={submitting}
                    className="rounded-lg bg-red-600 px-4 py-2 text-sm font-bold text-white hover:bg-red-700 disabled:opacity-50"
                  >
                    {submitting ? "Sending…" : "Send report"}
                  </button>
                  <button
                    type="button"
                    onClick={close}
                    disabled={submitting}
                    className="rounded-lg border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-900 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-50 dark:hover:bg-zinc-800"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}
