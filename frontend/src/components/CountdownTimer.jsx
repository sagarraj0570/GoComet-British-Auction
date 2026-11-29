import React, { useEffect, useState } from "react";

export default function CountdownTimer({
  closingTime,
  forcedClosingTime,
  status,
  triggerWindowX,
}) {
  const [timeLeft, setTimeLeft] = useState({
    minutes: 0,
    seconds: 0,
    totalSeconds: 0,
    isExpired: false,
  });
  const [forcedTimeLeft, setForcedTimeLeft] = useState({
    minutes: 0,
    seconds: 0,
    totalSeconds: 0,
  });

  useEffect(() => {
    if (!closingTime || status !== "ACTIVE") return;

    const updateTimers = () => {
      const now = new Date().getTime();
      const closing = new Date(closingTime).getTime();
      const forced = new Date(forcedClosingTime).getTime();

      const diffClosing = Math.max(0, Math.floor((closing - now) / 1000));
      const diffForced = Math.max(0, Math.floor((forced - now) / 1000));

      setTimeLeft({
        minutes: Math.floor(diffClosing / 60),
        seconds: diffClosing % 60,
        totalSeconds: diffClosing,
        isExpired: diffClosing <= 0,
      });

      setForcedTimeLeft({
        minutes: Math.floor(diffForced / 60),
        seconds: diffForced % 60,
        totalSeconds: diffForced,
      });
    };

    updateTimers();
    const interval = setInterval(updateTimers, 1000);
    return () => clearInterval(interval);
  }, [closingTime, forcedClosingTime, status]);

  if (status !== "ACTIVE") {
    return (
      <div className="inline-flex items-center px-4 py-2 rounded-lg bg-slate-100 text-slate-700 font-semibold text-sm">
        Auction Status:{" "}
        <span className="ml-1 uppercase text-rose-600">{status}</span>
      </div>
    );
  }

  const isInsideWindow =
    triggerWindowX && timeLeft.totalSeconds <= triggerWindowX * 60;

  return (
    <div className="flex flex-wrap items-center gap-4">
      <div
        className={`px-4 py-3 rounded-xl border flex items-center gap-3 transition-colors ${
          isInsideWindow
            ? "bg-amber-50 border-amber-300 text-amber-900 animate-pulse"
            : "bg-emerald-50 border-emerald-200 text-emerald-900"
        }`}
      >
        <div className="text-2xl font-black font-mono tracking-tight">
          {String(timeLeft.minutes).padStart(2, "0")}:
          {String(timeLeft.seconds).padStart(2, "0")}
        </div>
        <div className="text-xs">
          <div className="font-bold uppercase tracking-wider">
            {isInsideWindow ? "⚠️ Trigger Window Active" : "Closing In"}
          </div>
          <div className="text-slate-500 font-normal">
            {isInsideWindow
              ? `Bids extend auction by Y min`
              : `Regular closing`}
          </div>
        </div>
      </div>

      <div className="text-xs text-slate-500">
        <div>
          Hard Ceiling (Forced Close):{" "}
          <span className="font-mono font-semibold text-slate-700">
            {String(forcedTimeLeft.minutes).padStart(2, "0")}m{" "}
            {String(forcedTimeLeft.seconds).padStart(2, "0")}s
          </span>
        </div>
        <div>Auction cannot extend beyond forced closing time</div>
      </div>
    </div>
  );
}
