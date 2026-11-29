import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { fetchRFQDetails, updateRFQ } from '../api'

export default function EditRFQPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [rfq, setRfq] = useState(null)

  const [form, setForm] = useState({
    name: '',
    reference_id: '',
    bid_start_time: '',
    initial_closing_time: '',
    forced_closing_time: '',
    pickup_date: '',
    trigger_window_x: 5,
    extension_duration_y: 5,
    trigger_on_bid: true,
    trigger_on_rank_change: true,
    trigger_on_l1_change: true,
  })

  const formatToLocalISO = (isoStr) => {
    if (!isoStr) return ''
    const d = new Date(isoStr)
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
  }

  useEffect(() => {
    const loadRFQ = async () => {
      try {
        const data = await fetchRFQDetails(id)
        setRfq(data)
        setForm({
          name: data.name,
          reference_id: data.reference_id,
          bid_start_time: formatToLocalISO(data.bid_start_time),
          initial_closing_time: formatToLocalISO(data.initial_closing_time),
          forced_closing_time: formatToLocalISO(data.forced_closing_time),
          pickup_date: formatToLocalISO(data.pickup_date),
          trigger_window_x: data.trigger_window_x,
          extension_duration_y: data.extension_duration_y,
          trigger_on_bid: data.trigger_on_bid,
          trigger_on_rank_change: data.trigger_on_rank_change,
          trigger_on_l1_change: data.trigger_on_l1_change,
        })
      } catch (err) {
        console.error('Failed to load RFQ:', err)
        setError('Failed to load RFQ details for editing.')
      } finally {
        setLoading(false)
      }
    }
    loadRFQ()
  }, [id])

  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(timer)
  }, [])

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target
    setForm((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  // Check if editing is permitted
  const hasStarted = rfq && new Date(rfq.bid_start_time).getTime() <= now
  const hasBids = rfq && rfq.bids && rfq.bids.length > 0
  const isClosed = rfq && rfq.status !== 'ACTIVE'
  const isEditable = !hasStarted && !hasBids && !isClosed

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!isEditable) {
      setError('Cannot edit RFQ: Bidding has already started, bids have been placed, or auction is closed.')
      return
    }

    setSubmitting(true)
    setError('')

    try {
      const payload = {
        name: form.name.trim(),
        bid_start_time: new Date(form.bid_start_time).toISOString(),
        initial_closing_time: new Date(form.initial_closing_time).toISOString(),
        forced_closing_time: new Date(form.forced_closing_time).toISOString(),
        pickup_date: new Date(form.pickup_date).toISOString(),
        trigger_window_x: Number(form.trigger_window_x),
        extension_duration_y: Number(form.extension_duration_y),
        trigger_on_bid: form.trigger_on_bid,
        trigger_on_rank_change: form.trigger_on_rank_change,
        trigger_on_l1_change: form.trigger_on_l1_change,
      }

      await updateRFQ(id, payload)
      navigate(`/rfqs/${id}`)
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Failed to update RFQ.'
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg))
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return <div className="py-20 text-center text-slate-400 font-medium text-sm">Loading RFQ for editing...</div>
  }

  return (
    <div className="max-w-3xl mx-auto px-4 py-10">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Link to={`/rfqs/${id}`} className="text-xs font-semibold text-blue-600 hover:underline">
              ← Back to Auction
            </Link>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Edit Reverse Auction (RFQ)</h1>
          <p className="text-sm text-slate-500 mt-1">
            Modify auction parameters and schedule before bidding begins.
          </p>
        </div>
        <span className="font-mono text-xs font-bold bg-slate-100 text-slate-600 px-3 py-1.5 rounded-full uppercase">
          {form.reference_id}
        </span>
      </div>

      {/* Editing Restrictions Warning */}
      {!isEditable && (
        <div className="mb-6 p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
          <div className="font-bold flex items-center gap-1.5 mb-1">
            ⚠️ Editing Restricted
          </div>
          <div>
            {hasStarted && 'Bidding has already started for this auction. '}
            {hasBids && 'One or more bids have already been placed. '}
            {isClosed && `This auction is currently ${rfq.status}. `}
            Modifications are permitted only before the start time and when 0 bids exist.
          </div>
        </div>
      )}

      {error && (
        <div className="mb-6 p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-semibold">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-white rounded-2xl border border-slate-200 p-8 shadow-sm space-y-6">
        {/* RFQ Basics */}
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">1. Auction Details</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">RFQ Name *</label>
              <input
                type="text"
                name="name"
                required
                disabled={!isEditable}
                value={form.name}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50 disabled:text-slate-500"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Reference ID <span className="text-[10px] text-slate-400 lowercase">(immutable)</span>
              </label>
              <input
                type="text"
                name="reference_id"
                disabled
                value={form.reference_id}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-slate-100 text-slate-500 cursor-not-allowed font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Pickup / Service Date *</label>
              <input
                type="datetime-local"
                name="pickup_date"
                required
                disabled={!isEditable}
                value={form.pickup_date}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
            </div>
          </div>
        </div>

        {/* Timelines */}
        <div className="border-t border-slate-100 pt-6">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">2. Bidding Schedule</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Bid Start Time *</label>
              <input
                type="datetime-local"
                name="bid_start_time"
                required
                disabled={!isEditable}
                value={form.bid_start_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Initial Closing Time *</label>
              <input
                type="datetime-local"
                name="initial_closing_time"
                required
                disabled={!isEditable}
                value={form.initial_closing_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Forced Closing Time *</label>
              <input
                type="datetime-local"
                name="forced_closing_time"
                required
                disabled={!isEditable}
                value={form.forced_closing_time}
                onChange={handleChange}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
              <span className="text-[10px] text-slate-400">Must be strictly later than closing time.</span>
            </div>
          </div>
        </div>

        {/* Extension Parameters */}
        <div className="border-t border-slate-100 pt-6">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4">3. Extension Engine Rules</h2>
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
                disabled={!isEditable}
                value={form.trigger_window_x}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
              <span className="text-xs text-slate-400">Triggers if activity happens in the last X minutes.</span>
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
                disabled={!isEditable}
                value={form.extension_duration_y}
                onChange={handleChange}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:bg-slate-50"
              />
              <span className="text-xs text-slate-400">Minutes added when triggered.</span>
            </div>
          </div>

          <div className="space-y-2.5 bg-slate-50 p-4 rounded-xl border border-slate-200">
            <div className="text-xs font-bold uppercase text-slate-600 mb-1">Active Extension Triggers:</div>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_bid"
                disabled={!isEditable}
                checked={form.trigger_on_bid}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>Trigger A: Any accepted bid submitted during the last X minutes</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_rank_change"
                disabled={!isEditable}
                checked={form.trigger_on_rank_change}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>Trigger B: Any supplier ranking changes during the last X minutes</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                name="trigger_on_l1_change"
                disabled={!isEditable}
                checked={form.trigger_on_l1_change}
                onChange={handleChange}
                className="w-4 h-4 text-blue-600 rounded"
              />
              <span>Trigger C: The identity of the L1 supplier changes during the last X minutes</span>
            </label>
          </div>
        </div>

        {/* Buttons */}
        <div className="flex items-center justify-end gap-3 pt-6 border-t border-slate-100">
          <button
            type="button"
            onClick={() => navigate(`/rfqs/${id}`)}
            className="px-4 py-2.5 rounded-xl text-sm font-semibold text-slate-600 hover:bg-slate-100 transition"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || !isEditable}
            className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm transition shadow-sm disabled:opacity-50"
          >
            {submitting ? 'Saving Changes...' : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  )
}
