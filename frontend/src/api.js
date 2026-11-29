import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000/api";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

export const fetchRFQs = async () => {
  const res = await api.get("/rfqs");
  return res.data;
};

export const fetchRFQDetails = async (id) => {
  const res = await api.get(`/rfqs/${id}`);
  return res.data;
};

export const createRFQ = async (payload) => {
  const res = await api.post("/rfqs", payload);
  return res.data;
};

export const updateRFQ = async (id, payload) => {
  const res = await api.put(`/rfqs/${id}`, payload);
  return res.data;
};

export const submitBid = async (rfqId, payload) => {
  const res = await api.post(`/rfqs/${rfqId}/bids`, payload);
  return res.data;
};

export const forceCloseRFQ = async (rfqId) => {
  const res = await api.post(`/rfqs/${rfqId}/force-close`);
  return res.data;
};
