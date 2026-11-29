import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchRFQs } from "../api";

export default function RFQListPage() {
  const [rfqs, setRfqs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    let isMounted = true;

    const loadData = async () => {
      try {
        const data = await fetchRFQs();
        if (isMounted) {
          setRfqs(data);
          setNow(Date.now());
        }
      } catch (err) {
        console.error("Failed to load RFQs:", err);
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    loadData();
    const interval = setInterval(loadData, 5000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  const filteredRfqs = rfqs.filter((r) => {
    const matchesFilter = filter === "ALL" || r.status === filter;
    const matchesSearch =
      r.name.toLowerCase().includes(search.toLowerCase()) ||
      r.reference_id.toLowerCase().includes(search.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">
            Reverse Auctions (RFQs)
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Suppliers compete in real time by lowering quotation prices. Lowest
            valid quote becomes L1.
          </p>
        </div>
        <Link
          to="/create"
          className="inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-blue-600 text-white font-semibold text-sm hover:bg-blue-700 transition shadow-sm"
        >
          + Create New Auction
        </Link>
      </div>

      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mb-6">
        <div className="flex items-center gap-1.5 p-1 bg-slate-200/60 rounded-xl w-full sm:w-auto">
          {["ALL", "ACTIVE", "CLOSED", "FORCE_CLOSED"].map((tab) => (
            <button
              key={tab}
              onClick={() => setFilter(tab)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase transition ${
                filter === tab
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {tab.replace("_", " ")}
            </button>
          ))}
        </div>

        <input
          type="text"
          placeholder="Search by RFQ name or ID..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full sm:w-72 px-3.5 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
        />
      </div>

      {loading ? (
        <div className="py-20 text-center text-slate-400 font-medium text-sm">
          Loading auctions...
        </div>
      ) : filteredRfqs.length === 0 ? (
        <div className="py-20 text-center bg-white rounded-2xl border border-slate-200 p-8">
          <div className="text-slate-400 text-base font-semibold">
            No auctions found
          </div>
          <p className="text-slate-500 text-sm mt-1">
            Create an RFQ to start a new reverse auction.
          </p>
          <Link
            to="/create"
            className="inline-block mt-4 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700"
          >
            Create RFQ
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredRfqs.map((rfq) => {
            const isActive = rfq.status === "ACTIVE";
            const isForceClosed = rfq.status === "FORCE_CLOSED";

            return (
              <div
                key={rfq.id}
                className="bg-white rounded-2xl border border-slate-200 p-6 flex flex-col justify-between hover:shadow-md transition-shadow relative overflow-hidden"
              >
                <div className="flex items-start justify-between gap-2 mb-3">
                  <span className="text-xs font-mono font-bold text-slate-500 uppercase tracking-wider">
                    {rfq.reference_id}
                  </span>
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                      isActive
                        ? "bg-emerald-100 text-emerald-800"
                        : isForceClosed
                          ? "bg-rose-100 text-rose-800"
                          : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {rfq.status.replace("_", " ")}
                  </span>
                </div>

                <h2 className="text-lg font-bold text-slate-900 leading-snug line-clamp-2 mb-4">
                  {rfq.name}
                </h2>

                <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 mb-4">
                  <div className="text-xs text-slate-500 font-medium">
                    Current Lowest Bid (L1)
                  </div>
                  <div className="text-2xl font-black text-slate-900 font-mono mt-0.5">
                    {rfq.current_lowest_bid
                      ? `₹${Number(rfq.current_lowest_bid).toLocaleString("en-IN")}`
                      : "No bids yet"}
                  </div>
                  {rfq.current_l1_supplier && (
                    <div className="text-xs font-semibold text-emerald-700 mt-1">
                      👑 L1: {rfq.current_l1_supplier}
                    </div>
                  )}
                </div>

                <div className="text-xs text-slate-600 space-y-1.5 mb-6">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Current Closing:</span>
                    <span className="font-semibold text-slate-700">
                      {new Date(rfq.current_closing_time).toLocaleTimeString(
                        [],
                        { hour: "2-digit", minute: "2-digit" },
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Forced Closing:</span>
                    <span className="font-semibold text-slate-700">
                      {new Date(rfq.forced_closing_time).toLocaleTimeString(
                        [],
                        { hour: "2-digit", minute: "2-digit" },
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">
                      Total Bids Submitted:
                    </span>
                    <span className="font-semibold text-slate-700">
                      {rfq.total_bids_count} bids
                    </span>
                  </div>
                </div>

                <div className="flex gap-2">
                  <Link
                    to={`/rfqs/${rfq.id}`}
                    className="flex-1 py-2.5 px-4 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold text-sm text-center transition block"
                  >
                    View Auction & Bids →
                  </Link>
                  {isActive &&
                    new Date(rfq.bid_start_time).getTime() > now &&
                    rfq.total_bids_count === 0 && (
                      <Link
                        to={`/rfqs/${rfq.id}/edit`}
                        className="py-2.5 px-3.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 font-semibold text-sm text-center transition block"
                        title="Edit RFQ"
                      >
                        Edit
                      </Link>
                    )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
