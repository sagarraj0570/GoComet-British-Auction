import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createRFQ } from "../api";

const getInitialForm = () => {
  const now = new Date();
  const formatDateTime = (date) =>
    new Date(date.getTime() - date.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 16);

  return {
    name: "Delhi to Mumbai 32ft Container Transport",
    reference_id: `RFQ-DEL-MUM-${Math.floor(1000 + Math.random() * 9000)}`,
    bid_start_time: formatDateTime(new Date(now.getTime() + 10 * 60000)),
    initial_closing_time: formatDateTime(new Date(now.getTime() + 40 * 60000)),
    forced_closing_time: formatDateTime(new Date(now.getTime() + 70 * 60000)),
    pickup_date: formatDateTime(new Date(now.getTime() + 48 * 3600000)),
    trigger_window_x: 5,
    extension_duration_y: 5,
    trigger_on_bid: true,
    trigger_on_rank_change: true,
    trigger_on_l1_change: true,
  };
};

export default function CreateRFQPage() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState(getInitialForm);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      const payload = {
        ...form,
        bid_start_time: new Date(form.bid_start_time).toISOString(),
        initial_closing_time: new Date(form.initial_closing_time).toISOString(),
        forced_closing_time: new Date(form.forced_closing_time).toISOString(),
        pickup_date: new Date(form.pickup_date).toISOString(),
        trigger_window_x: Number(form.trigger_window_x),
        extension_duration_y: Number(form.extension_duration_y),
      };

      const res = await createRFQ(payload);
      navigate(`/rfqs/${res.id}`);
    } catch (err) {
      const msg =
        err.response?.data?.detail || err.message || "Failed to create RFQ.";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-4 py-10">
      <div className="mb-8">
        <h1 className="text-2xl font-black text-slate-900 tracking-tight">
          Create New Reverse Auction (RFQ)
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Configure auction parameters, closing times, and extension trigger
          rules.
        </p>
      </div>

      {error && (
        <div className="mb-6 p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-semibold">
          {error}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-2xl border border-slate-200 p-8 shadow-sm space-y-6"
      >
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">
            1. Auction Details
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                RFQ Name *
              </label>
              <input
                type="text"
                name="name"
                required
                value={form.name}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Reference ID *
              </label>
              <input
                type="text"
                name="reference_id"
                required
                value={form.reference_id}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Pickup / Service Date *
              </label>
              <input
                type="datetime-local"
                name="pickup_date"
                required
                value={form.pickup_date}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
              />
            </div>
          </div>
        </div>

        <div className="border-t border-slate-100 pt-6">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">
            2. Bidding Schedule
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Bid Start Time *
              </label>
              <input
                type="datetime-local"
                name="bid_start_time"
                required
                value={form.bid_start_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Initial Closing Time *
              </label>
              <input
                type="datetime-local"
                name="initial_closing_time"
                required
                value={form.initial_closing_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Forced Closing Time *
              </label>
              <input
                type="datetime-local"
                name="forced_closing_time"
                required
                value={form.forced_closing_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none"
              />
              <span className="text-[10px] text-slate-400">
                Hard limit; cannot extend past this.
              </span>
            </div>
          </div>
        </div>

        <div className="border-t border-slate-100 pt-6">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">
            3. Extension Engine Rules
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Trigger Window X (Minutes) *
              </label>
              <input
                type="number"
                min="1"
                max="60"
                name="trigger_window_x"
                required
                value={form.trigger_window_x}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
              />
              <span className="text-xs text-slate-400">
                Triggers if activity happens in the last X minutes.
              </span>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Extension Duration Y (Minutes) *
              </label>
              <input
                type="number"
                min="1"
                max="60"
                name="extension_duration_y"
                required
                value={form.extension_duration_y}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
              />
              <span className="text-xs text-slate-400">
                How many minutes are added when triggered.
              </span>
            </div>
          </div>

          <div className="space-y-2.5 bg-slate-50 p-4 rounded-xl border border-slate-200">
            <div className="text-xs font-bold uppercase text-slate-600 mb-1">
              Active Extension Triggers:
            </div>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_bid"
                checked={form.trigger_on_bid}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>
                Trigger A: Any accepted bid submitted during the last X minutes
              </span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_rank_change"
                checked={form.trigger_on_rank_change}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>
                Trigger B: Any supplier ranking changes during the last X
                minutes
              </span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_l1_change"
                checked={form.trigger_on_l1_change}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>
                Trigger C: The identity of the L1 supplier changes during the
                last X minutes
              </span>
            </label>
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 pt-6 border-t border-slate-100">
          <button
            type="button"
            onClick={() => navigate("/")}
            className="px-4 py-2.5 rounded-xl text-sm font-semibold text-slate-600 hover:bg-slate-100 transition"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm transition shadow-sm disabled:opacity-50"
          >
            {submitting ? "Creating RFQ..." : "Publish Auction"}
          </button>
        </div>
      </form>
    </div>
  );
}
