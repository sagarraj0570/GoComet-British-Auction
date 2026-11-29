import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar";
import CreateRFQPage from "./pages/CreateRFQPage";
import EditRFQPage from "./pages/EditRFQPage";
import RFQDetailPage from "./pages/RFQDetailPage";
import RFQListPage from "./pages/RFQListPage";

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50 flex flex-col font-sans">
        <Navbar />
        <main className="flex-1">
          <Routes>
            <Route path="/" element={<RFQListPage />} />
            <Route path="/create" element={<CreateRFQPage />} />
            <Route path="/rfqs/:id/edit" element={<EditRFQPage />} />
            <Route path="/rfqs/:id" element={<RFQDetailPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <footer className="border-t border-slate-200 bg-white py-6 text-center text-xs text-slate-400">
          GoComet Simplified RFQ British Reverse Auction System
        </footer>
      </div>
    </BrowserRouter>
  );
}
