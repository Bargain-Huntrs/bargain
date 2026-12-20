"use client";

import { useState } from "react";
import { authService } from "@/lib/authService";
import { normalizePhone } from "@/lib/phone";

interface Props {
  phone: string;
  onVerified: (phoneProof: string) => void;
  onError?: (msg: string) => void;
  autoSend?: boolean;
  compact?: boolean;
}

/** Telnyx Verify SMS OTP flow: API sends a code → user confirms → server-signed proof. */
export default function PhoneVerify({ phone, onVerified, onError, compact }: Props) {
  const [step, setStep] = useState<"idle" | "sending" | "sent" | "verifying" | "done">("idle");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const e164 = normalizePhone(phone) ?? phone;

  const fail = (msg: string) => {
    setError(msg);
    onError?.(msg);
    setStep(step === "verifying" ? "sent" : "idle");
  };

  const sendCode = async () => {
    if (!normalizePhone(phone)) {
      setError("Enter a valid phone number — US numbers work with or without +1");
      return;
    }
    setError("");
    setStep("sending");
    const r = await authService.sendPhoneCode(e164);
    if (r.success) {
      setStep("sent");
    } else {
      fail(r.error || "Couldn't send SMS — check the number and try again");
    }
  };

  const verifyCode = async () => {
    setError("");
    setStep("verifying");
    const r = await authService.confirmPhoneCode(e164, code.trim());
    if (r.success && r.phoneProof) {
      setStep("done");
      onVerified(r.phoneProof);
    } else {
      fail(r.error || "Wrong code — try again");
    }
  };

  return (
    <div className="space-y-2">
      {step !== "sent" && step !== "verifying" && step !== "done" && (
        <button
          type="button"
          onClick={sendCode}
          disabled={step === "sending"}
          className={compact
            ? "px-3 py-1.5 text-xs bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
            : "w-full py-2 text-sm bg-white/10 border border-white/20 text-white rounded-lg hover:bg-white/15 disabled:opacity-50"}
        >
          {step === "sending" ? "Sending SMS…" : "Verify via SMS"}
        </button>
      )}
      {(step === "sent" || step === "verifying") && (
        <div className="flex gap-2">
          <input
            type="text"
            inputMode="numeric"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 8))}
            placeholder="Code from SMS"
            className={compact
              ? "flex-1 rounded-lg border border-amber-300 bg-white px-3 py-2 text-base text-zinc-900 placeholder-zinc-400 focus:border-blue-500 focus:outline-none dark:border-amber-800 dark:bg-zinc-950 dark:text-zinc-50 dark:placeholder-zinc-500"
              : "flex-1 px-3 py-2 rounded-lg bg-white/10 border border-white/20 text-white placeholder-slate-500 text-base focus:outline-none focus:border-blue-500"}
          />
          <button
            type="button"
            onClick={verifyCode}
            disabled={code.length < 4 || step === "verifying"}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
          >
            {step === "verifying" ? "…" : "Verify"}
          </button>
        </div>
      )}
      {step === "sent" && (
        <p className={`text-xs ${compact ? "text-amber-800 dark:text-amber-300" : "text-slate-400"}`}>
          Code sent to {phone} — valid for 15 min. Resending while it&apos;s valid texts the same code again.
        </p>
      )}
      {error && <p className={`text-xs ${compact ? "text-red-700 dark:text-red-300" : "text-red-400"}`}>{error}</p>}
    </div>
  );
}
