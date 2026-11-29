import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchRFQDetails, forceCloseRFQ, submitBid } from "../api";
import CountdownTimer from "../components/CountdownTimer";

const getInitialBidForm = () => ({
  supplier_name: "SafeTrans Freight",
  freight_charges: "",
  origin_charges: "2000",
  destination_charges: "3000",
  transit_time_days: 3,
  quote_validity_date: new Date(Date.now() + 14 * 86400000)
    .toISOString()
    .slice(0, 10),
});

export default function RFQDetailPage() {
  const { id } = useParams();
  const [rfq, setRfq] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [bidSuccessMsg, setBidSuccessMsg] = useState("");
  const [bidForm, setBidForm] = useState(getInitialBidForm);
  const [submittingBid, setSubmittingBid] = useState(false);
  const [currentTime, setCurrentTime] = useState(() => Date.now());

  const loadData = useCallback(async () => {
    try {
      const data = await fetchRFQDetails(id);
      setRfq(data);
      setCurrentTime(Date.now());
    } catch (err) {
      console.error("Error loading RFQ details:", err);
      setError("Failed to load auction details.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    let isMounted = true;

    const fetchData = async () => {
      try {
        const data = await fetchRFQDetails(id);
        if (isMounted) {
          setRfq(data);
          setCurrentTime(Date.now());
        }
      } catch (err) {
        console.error("Error loading RFQ details:", err);
        if (isMounted) {
          setError("Failed to load auction details.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [id]);

  const handleBidChange = (e) => {
    setBidForm({ ...bidForm, [e.target.name]: e.target.value });
  };

  const calculatedTotal =
    (Number(bidForm.freight_charges) || 0) +
    (Number(bidForm.origin_charges) || 0) +
    (Number(bidForm.destination_charges) || 0);

  const handleBidSubmit = async (e) => {
    e.preventDefault();
    setSubmittingBid(true);
    setError("");
    setBidSuccessMsg("");

    try {
      const payload = {
        supplier_name: bidForm.supplier_name.trim(),
        freight_charges: Number(bidForm.freight_charges),
        origin_charges: Number(bidForm.origin_charges),
        destination_charges: Number(bidForm.destination_charges),
        transit_time_days: Number(bidForm.transit_time_days),
        quote_validity_date: new Date(
          bidForm.quote_validity_date,
        ).toISOString(),
      };

      const res = await submitBid(id, payload);
      setBidSuccessMsg(res.message);
      setBidForm((prev) => ({ ...prev, freight_charges: "" }));
      loadData();
    } catch (err) {
      const msg =
        err.response?.data?.detail || err.message || "Bid submission failed.";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setSubmittingBid(false);
    }
  };

  const handleForceClose = async () => {
    if (
      !window.confirm(
        "Are you sure you want to force-close this auction immediately?",
      )
    )
      return;
    try {
      await forceCloseRFQ(id);
      loadData();
    } catch (err) {
      alert(
        "Failed to force close auction: " +
          (err.response?.data?.detail || err.message),
      );
    }
  };

  if (loading) {
    return (
      <div className="py-20 text-center text-slate-400 font-medium">
        Loading auction...
      </div>
    );
  }

  if (!rfq) {
    return (
      <div className="py-20 text-center text-rose-500 font-bold">
        {error || "RFQ not found."}
      </div>
    );
  }

  const isActive = rfq.status === "ACTIVE";

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Top Header Card */}
      <div className="bg-white rounded-3xl border border-slate-200 p-6 sm:p-8 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <span className="font-mono text-xs font-bold bg-slate-100 text-slate-600 px-3 py-1 rounded-full uppercase">
                {rfq.reference_id}
              </span>
              <span
                className={`text-xs font-bold px-3 py-1 rounded-full uppercase ${
                  isActive
                    ? "bg-emerald-100 text-emerald-800"
                    : rfq.status === "FORCE_CLOSED"
                      ? "bg-rose-100 text-rose-800"
                      : "bg-slate-100 text-slate-800"
                }`}
              >
                {rfq.status.replace("_", " ")}
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {rfq.name}
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Pickup Date: {new Date(rfq.pickup_date).toLocaleDateString()} |
              Started: {new Date(rfq.bid_start_time).toLocaleTimeString()}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4">
            <CountdownTimer
              closingTime={rfq.current_closing_time}
              forcedClosingTime={rfq.forced_closing_time}
              status={rfq.status}
              triggerWindowX={rfq.trigger_window_x}
            />

            {isActive &&
              (new Date(rfq.bid_start_time).getTime() > currentTime &&
              rfq.bids.length === 0 ? (
                <Link
                  to={`/rfqs/${id}/edit`}
                  className="px-3.5 py-2 rounded-xl text-xs font-bold bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200 transition inline-flex items-center gap-1.5"
                >
                  <svg
                    className="w-3.5 h-3.5"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
                    />
                  </svg>
                  Edit RFQ
                </Link>
              ) : (
                <span
                  title={
                    rfq.bids.length > 0
                      ? "Editing locked: Bids have already been submitted"
                      : "Editing locked: Auction bidding has already started"
                  }
                  className="px-3.5 py-2 rounded-xl text-xs font-medium bg-slate-100 text-slate-400 border border-slate-200 cursor-not-allowed inline-flex items-center gap-1.5"
                >
                  <svg
                    className="w-3.5 h-3.5 text-slate-400"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
                    />
                  </svg>
                  Edit (Locked)
                </span>
              ))}

            {isActive && (
              <button
                onClick={handleForceClose}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200 transition"
              >
                Force Close Auction
              </button>
            )}
          </div>
        </div>

        <div className="mt-6 pt-6 border-t border-slate-100 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <span className="text-slate-400">Trigger Window X:</span>{" "}
            <span className="font-bold text-slate-800">
              {rfq.trigger_window_x} min
            </span>
          </div>
          <div>
            <span className="text-slate-400">Extension Duration Y:</span>{" "}
            <span className="font-bold text-slate-800">
              +{rfq.extension_duration_y} min
            </span>
          </div>
          <div className="col-span-2">
            <span className="text-slate-400">Extension Triggers:</span>{" "}
            <span className="font-semibold text-slate-700">
              {[
                rfq.trigger_on_bid && "Any Bid in X",
                rfq.trigger_on_rank_change && "Rank Change in X",
                rfq.trigger_on_l1_change && "L1 Change in X",
              ]
                .filter(Boolean)
                .join(" • ")}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        <div className="lg:col-span-5 space-y-8">
          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-black text-slate-900 tracking-tight">
                Supplier Rankings
              </h2>
              <span className="text-xs font-semibold text-slate-400">
                {rfq.rankings.length} Active Suppliers
              </span>
            </div>

            {rfq.rankings.length === 0 ? (
              <div className="p-8 text-center text-slate-400 text-sm">
                No bids submitted yet. Be the first to quote!
              </div>
            ) : (
              <div className="space-y-3">
                {rfq.rankings.map((rank) => {
                  const isL1 = rank.rank === 1;
                  return (
                    <div
                      key={rank.supplier_name}
                      className={`p-4 rounded-2xl border transition-all flex items-center justify-between ${
                        isL1
                          ? "bg-emerald-50/80 border-emerald-300 ring-1 ring-emerald-400/50 shadow-sm"
                          : "bg-white border-slate-200 hover:border-slate-300"
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div
                          className={`w-9 h-9 rounded-xl font-mono font-black text-sm flex items-center justify-center ${
                            isL1
                              ? "bg-emerald-600 text-white"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {rank.rank_label}
                        </div>
                        <div>
                          <div className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                            {rank.supplier_name}
                            {isL1 && <span className="text-xs">👑</span>}
                          </div>
                          <div className="text-[11px] text-slate-400 font-medium">
                            Transit: {rank.transit_time_days} days | Submitted:{" "}
                            {new Date(rank.submitted_at).toLocaleTimeString(
                              [],
                              { hour: "2-digit", minute: "2-digit" },
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="text-right">
                        <div className="font-mono font-black text-base text-slate-900">
                          ₹{Number(rank.total_quote).toLocaleString("en-IN")}
                        </div>
                        <div className="text-[10px] text-slate-400">
                          F: ₹
                          {Number(rank.freight_charges).toLocaleString("en-IN")}{" "}
                          + O/D
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
            <h2 className="text-lg font-black text-slate-900 tracking-tight mb-1">
              Submit Supplier Quote
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Enter quote breakdown. Lower total quote increases your ranking.
            </p>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold">
                {error}
              </div>
            )}
            {bidSuccessMsg && (
              <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold">
                ✓ {bidSuccessMsg}
              </div>
            )}

            {!isActive ? (
              <div className="p-6 text-center bg-slate-50 rounded-2xl text-slate-400 text-sm font-semibold">
                Bidding is closed for this auction.
              </div>
            ) : (
              <form onSubmit={handleBidSubmit} className="space-y-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                    Carrier / Supplier *
                  </label>
                  <input
                    type="text"
                    name="supplier_name"
                    required
                    value={bidForm.supplier_name}
                    onChange={handleBidChange}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                    placeholder="e.g. SafeTrans Logistics"
                  />
                </div>

                <div className="grid grid-cols-3 gap-2.5">
                  <div>
                    <label className="block text-[10px] font-bold text-slate-700 uppercase mb-1">
                      Freight (₹) *
                    </label>
                    <input
                      type="number"
                      name="freight_charges"
                      required
                      min="0"
                      step="100"
                      value={bidForm.freight_charges}
                      onChange={handleBidChange}
                      className="w-full px-2.5 py-2 rounded-xl border border-slate-300 text-xs font-mono focus:ring-2 focus:ring-blue-500 outline-none"
                      placeholder="e.g. 40000"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold text-slate-700 uppercase mb-1">
                      Origin (₹) *
                    </label>
                    <input
                      type="number"
                      name="origin_charges"
                      required
                      min="0"
                      step="100"
                      value={bidForm.origin_charges}
                      onChange={handleBidChange}
                      className="w-full px-2.5 py-2 rounded-xl border border-slate-300 text-xs font-mono focus:ring-2 focus:ring-blue-500 outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold text-slate-700 uppercase mb-1">
                      Dest (₹) *
                    </label>
                    <input
                      type="number"
                      name="destination_charges"
                      required
                      min="0"
                      step="100"
                      value={bidForm.destination_charges}
                      onChange={handleBidChange}
                      className="w-full px-2.5 py-2 rounded-xl border border-slate-300 text-xs font-mono focus:ring-2 focus:ring-blue-500 outline-none"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[10px] font-bold text-slate-700 uppercase mb-1">
                      Transit Days *
                    </label>
                    <input
                      type="number"
                      name="transit_time_days"
                      required
                      min="1"
                      value={bidForm.transit_time_days}
                      onChange={handleBidChange}
                      className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold text-slate-700 uppercase mb-1">
                      Quote Validity *
                    </label>
                    <input
                      type="date"
                      name="quote_validity_date"
                      required
                      value={bidForm.quote_validity_date}
                      onChange={handleBidChange}
                      className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none"
                    />
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-600 uppercase">
                    Calculated Total:
                  </span>
                  <span className="text-lg font-black font-mono text-blue-600">
                    ₹{calculatedTotal.toLocaleString("en-IN")}
                  </span>
                </div>

                <button
                  type="submit"
                  disabled={submittingBid || !bidForm.freight_charges}
                  className="w-full py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-bold text-sm transition shadow-sm disabled:opacity-50"
                >
                  {submittingBid ? "Submitting Quote..." : "Submit Quote Now"}
                </button>
              </form>
            )}
          </div>
        </div>

        <div className="lg:col-span-7 space-y-8">
          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-black text-slate-900 tracking-tight">
                Bid History (Permanent Audit)
              </h2>
              <span className="text-xs text-slate-400 font-medium">
                {rfq.bids.length} Submissions
              </span>
            </div>

            {rfq.bids.length === 0 ? (
              <div className="py-12 text-center text-slate-400 text-sm">
                No bids placed yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-400 font-bold uppercase tracking-wider">
                      <th className="pb-3">Time</th>
                      <th className="pb-3">Supplier</th>
                      <th className="pb-3 text-right">Freight</th>
                      <th className="pb-3 text-right">O / D</th>
                      <th className="pb-3 text-right font-black text-slate-700">
                        Total Quote
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-medium">
                    {rfq.bids.map((b) => (
                      <tr
                        key={b.id}
                        className="hover:bg-slate-50/60 transition"
                      >
                        <td className="py-2.5 text-slate-400 font-mono">
                          {new Date(b.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                            second: "2-digit",
                          })}
                        </td>
                        <td className="py-2.5 font-bold text-slate-900">
                          {b.supplier_name}
                        </td>
                        <td className="py-2.5 text-right font-mono text-slate-600">
                          ₹{Number(b.freight_charges).toLocaleString("en-IN")}
                        </td>
                        <td className="py-2.5 text-right font-mono text-slate-400">
                          ₹
                          {Number(b.origin_charges) +
                            Number(b.destination_charges)}
                        </td>
                        <td className="py-2.5 text-right font-mono font-bold text-slate-900">
                          ₹{Number(b.total_quote).toLocaleString("en-IN")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
            <h2 className="text-lg font-black text-slate-900 tracking-tight mb-4">
              Auction Activity Log
            </h2>

            {rfq.activity_logs.length === 0 ? (
              <div className="py-12 text-center text-slate-400 text-sm">
                No activity recorded yet.
              </div>
            ) : (
              <div className="space-y-4 max-h-96 overflow-y-auto pr-2">
                {rfq.activity_logs.map((log) => {
                  let badgeColor = "bg-slate-100 text-slate-700";
                  if (log.event_type.includes("EXTENDED"))
                    badgeColor = "bg-amber-100 text-amber-800 font-bold";
                  if (log.event_type.includes("L1"))
                    badgeColor = "bg-emerald-100 text-emerald-800 font-bold";
                  if (log.event_type.includes("CLOSED"))
                    badgeColor = "bg-rose-100 text-rose-800 font-bold";

                  return (
                    <div
                      key={log.id}
                      className="p-3.5 rounded-2xl bg-slate-50 border border-slate-100 text-xs"
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] uppercase tracking-wider ${badgeColor}`}
                        >
                          {log.event_type.replace("_", " ")}
                        </span>
                        <span className="text-[10px] text-slate-400 font-mono">
                          {new Date(log.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                            second: "2-digit",
                          })}
                        </span>
                      </div>
                      <div className="font-semibold text-slate-800 mt-1">
                        {log.summary}
                      </div>
                      {log.details && (
                        <div className="text-[11px] text-slate-500 mt-0.5 font-normal">
                          {log.details}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
