"use client";

import { useState } from "react";

type FormState = "idle" | "submitting" | "success" | "error";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.bargainhuntrs.com";

/**
 * Sitewide feedback tab pinned to the left edge of every page. Opens a modal
 * that posts to /api/v1/contact/feedback, which emails the team inbox. Name
 * and email are optional; a hidden honeypot field trips basic bots.
 */
export default function FeedbackWidget() {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<FormState>("idle");
  const [form, setForm] = useState({ name: "", email: "", message: "", website: "" });

  function handleChange(
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  }

  function close() {
    setOpen(false);
    if (state === "success") {
      setState("idle");
      setForm({ name: "", email: "", message: "", website: "" });
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.message.trim()) return;
    setState("submitting");
    try {
      const response = await fetch(`${API_URL}/api/v1/contact/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: form.name.trim() || undefined,
          email: form.email.trim() || undefined,
          message: form.message.trim(),
          website: form.website,
        }),
      });
      if (!response.ok) throw new Error("Submission failed");
      setState("success");
    } catch {
      setState("error");
    }
  }

  const inputCls =
    "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-base text-zinc-900 placeholder-zinc-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-500";

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        aria-label="Give feedback"
        className="fixed bottom-3 right-3 z-40 flex h-8 items-center justify-center rounded-full border border-zinc-700/60 bg-zinc-900/85 px-3 text-[10px] font-semibold uppercase tracking-wider text-white/70 shadow-lg backdrop-blur transition hover:border-emerald-400/50 hover:text-emerald-300"
      >
        feedback
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4 sm:items-center"
          onClick={close}
          role="dialog"
          aria-modal="true"
          aria-label="Send feedback"
        >
          <div
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-zinc-900"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">
                  Send feedback
                </h2>
                <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                  Questions, ideas, or a deal we missed — we read every message.
                </p>
              </div>
              <button
                onClick={close}
                aria-label="Close"
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800"
              >
                <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            {state === "success" ? (
              <div className="py-8 text-center">
                <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-emerald-500 text-xl text-white shadow-lg">
                  ✓
                </div>
                <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">
                  Thanks for the feedback!
                </h3>
                <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                  Your message is on its way to the team.
                </p>
                <button
                  onClick={close}
                  className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white hover:bg-blue-700"
                >
                  Close
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="mt-4 space-y-3">
                {/* honeypot — invisible to humans */}
                <input
                  type="text"
                  name="website"
                  value={form.website}
                  onChange={handleChange}
                  tabIndex={-1}
                  autoComplete="off"
                  aria-hidden="true"
                  className="absolute left-[-9999px] top-[-9999px] h-0 w-0 opacity-0"
                />
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    name="name"
                    type="text"
                    placeholder="Name (optional)"
                    value={form.name}
                    onChange={handleChange}
                    maxLength={120}
                    className={inputCls}
                  />
                  <input
                    name="email"
                    type="email"
                    placeholder="Email (optional)"
                    value={form.email}
                    onChange={handleChange}
                    maxLength={255}
                    className={inputCls}
                  />
                </div>
                <textarea
                  name="message"
                  rows={4}
                  required
                  placeholder="What's on your mind?"
                  value={form.message}
                  onChange={handleChange}
                  maxLength={5000}
                  className={`${inputCls} resize-none`}
                />
                <button
                  type="submit"
                  disabled={state === "submitting" || !form.message.trim()}
                  className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {state === "submitting" ? "Sending…" : "Send feedback"}
                </button>
                {state === "error" && (
                  <p className="text-center text-xs text-rose-500">
                    Something went wrong — please try again.
                  </p>
                )}
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}
