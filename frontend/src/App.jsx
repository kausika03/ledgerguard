import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  ShieldCheck,
  FileText,
  Upload,
  AlertTriangle,
  Database,
  CheckCircle2,
  Copy,
  Check,
  RefreshCw,
  Search,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  Sparkles,
  Cpu,
  Layers,
  ArrowRight,
  TrendingDown
} from 'lucide-react';

const API_BASE = window.location.origin;

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard'); // 'dashboard' | 'erp'
  const [sampleInvoices, setSampleInvoices] = useState([]);
  const [selectedSample, setSelectedSample] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [report, setReport] = useState(null);
  const [currentFileBlob, setCurrentFileBlob] = useState(null);
  const [currentFileUrl, setCurrentFileUrl] = useState(null);
  const [currentFileName, setCurrentFileName] = useState('');
  const [currentFileType, setCurrentFileType] = useState('application/pdf');
  const [errorMessage, setErrorMessage] = useState(null);
  const [showJson, setShowJson] = useState(false);
  const [copiedDispute, setCopiedDispute] = useState(false);
  
  // ERP Explorer state
  const [erpData, setErpData] = useState({ purchase_orders: [], po_line_items: [], processed_invoices: [] });
  const [selectedErpTable, setSelectedErpTable] = useState('purchase_orders');
  const [erpSearch, setErpSearch] = useState('');
  const [healthStatus, setHealthStatus] = useState(null);

  // Load initial samples and health
  useEffect(() => {
    fetch(`${API_BASE}/sample-invoices`)
      .then(res => res.json())
      .then(data => {
        setSampleInvoices(data);
        if (data.length > 0) {
          // Auto load first sample
          handleSelectSample(data[3]); // Load INV-1004 (tampered) by default to immediately show the power of the auditor
        }
      })
      .catch(err => console.error("Error loading sample invoices:", err));

    fetch(`${API_BASE}/health`)
      .then(res => res.json())
      .then(data => setHealthStatus(data))
      .catch(err => console.error("Error loading health:", err));

    loadErpTables();
  }, []);

  const loadErpTables = () => {
    fetch(`${API_BASE}/erp/tables`)
      .then(res => res.json())
      .then(data => setErpData(data))
      .catch(err => console.error("Error loading ERP tables:", err));
  };

  const handleResetErpDb = async () => {
    try {
      const res = await fetch(`${API_BASE}/erp/reset`, { method: 'POST' });
      if (res.ok) {
        loadErpTables();
        if (selectedSample) {
          handleSelectSample(selectedSample);
        }
      }
    } catch (err) {
      console.error("Error resetting ERP DB:", err);
    }
  };

  const handleSelectSample = async (sample) => {
    setSelectedSample(sample);
    setIsProcessing(true);
    setErrorMessage(null);
    setCurrentFileName(sample.filename);
    setCurrentFileType('application/pdf');

    try {
      // 1. Fetch file blob
      const res = await fetch(`${API_BASE}/sample-invoices/${sample.filename}`);
      const blob = await res.blob();
      setCurrentFileBlob(blob);
      if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
      const url = URL.createObjectURL(blob);
      setCurrentFileUrl(url);

      // 2. Post to reconcile endpoint (repeatable sample preview: commit_to_erp = false)
      const formData = new FormData();
      formData.append('file', blob, sample.filename);
      formData.append('commit_to_erp', 'false');
      if (apiKey.trim()) {
        formData.append('gemini_api_key', apiKey.trim());
      }

      const auditRes = await fetch(`${API_BASE}/reconcile`, {
        method: 'POST',
        body: formData,
      });
      const reportJson = await auditRes.json();
      if (!auditRes.ok) {
        setErrorMessage(reportJson.detail || 'Reconciliation failed.');
        setReport(null);
      } else {
        setReport(reportJson);
      }
      loadErpTables();
    } catch (err) {
      console.error("Reconciliation error:", err);
      setErrorMessage(err.message || 'Network error during reconciliation.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setSelectedSample(null);
    setCurrentFileName(file.name);
    setCurrentFileType(file.type || 'application/pdf');
    setErrorMessage(null);
    setIsProcessing(true);

    try {
      setCurrentFileBlob(file);
      if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
      const url = URL.createObjectURL(file);
      setCurrentFileUrl(url);

      const formData = new FormData();
      formData.append('file', file, file.name);
      formData.append('commit_to_erp', 'true');
      if (apiKey.trim()) {
        formData.append('gemini_api_key', apiKey.trim());
      }

      const auditRes = await fetch(`${API_BASE}/reconcile`, {
        method: 'POST',
        body: formData,
      });
      const reportJson = await auditRes.json();
      if (!auditRes.ok) {
        setErrorMessage(reportJson.detail || 'Reconciliation failed.');
        setReport(null);
      } else {
        setReport(reportJson);
      }
      loadErpTables();
    } catch (err) {
      console.error("Upload & reconcile error:", err);
      setErrorMessage(err.message || 'Network error during file upload.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleCopyDispute = () => {
    if (report?.dispute_draft) {
      navigator.clipboard.writeText(report.dispute_draft);
      setCopiedDispute(true);
      setTimeout(() => setCopiedDispute(false), 2500);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Top Header */}
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-50 px-6 py-3.5 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="bg-emerald-500/10 border border-emerald-500/30 p-2 rounded-xl text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-lg tracking-tight text-white">LedgerGuard</span>
              <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                v1.0 Autonomous Agent
              </span>
            </div>
            <p className="text-xs text-slate-400">Autonomous B2B Invoice, GST & ERP Purchase-Order Reconciliation</p>
          </div>
        </div>

        {/* Tab Controls & Health Indicator */}
        <div className="flex items-center space-x-4">
          <div className="bg-slate-800/80 p-1 rounded-xl border border-slate-700/60 flex items-center space-x-1">
            <button
              onClick={() => setActiveTab('dashboard')}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                activeTab === 'dashboard'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <span className="flex items-center space-x-1.5">
                <FileText className="w-3.5 h-3.5" />
                <span>Audit Dashboard</span>
              </span>
            </button>
            <button
              onClick={() => {
                setActiveTab('erp');
                loadErpTables();
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                activeTab === 'erp'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <span className="flex items-center space-x-1.5">
                <Database className="w-3.5 h-3.5" />
                <span>SQLite ERP Explorer</span>
              </span>
            </button>
          </div>

          <div className="hidden lg:flex items-center space-x-2 text-xs bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg">
            <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></div>
            <span className="text-slate-400">Engine:</span>
            <span className="text-emerald-400 font-mono">100% Deterministic Math</span>
          </div>
        </div>
      </header>

      {/* Main Workspace Layout */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar: Controls & Sample Selector */}
        <aside className="w-80 border-r border-slate-800/80 bg-slate-900/40 p-4 flex flex-col justify-between overflow-y-auto">
          <div className="space-y-6">
            {/* Custom Upload Box */}
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
                Upload Custom Invoice
              </label>
              <label className="border border-dashed border-slate-700 hover:border-emerald-500/50 bg-slate-900/60 hover:bg-slate-800/40 p-4 rounded-xl cursor-pointer flex flex-col items-center justify-center transition-all group">
                <Upload className="w-6 h-6 text-slate-400 group-hover:text-emerald-400 mb-2 transition-colors" />
                <span className="text-xs font-medium text-slate-300 group-hover:text-white">Click or drag PDF/image</span>
                <span className="text-[10px] text-slate-500 mt-0.5">Supports PDF, PNG, JPG</span>
                <input
                  type="file"
                  accept="application/pdf,image/png,image/jpeg"
                  className="hidden"
                  onChange={handleFileUpload}
                />
              </label>
            </div>

            {/* Pre-seeded Sample Invoices */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Pre-Loaded Fixtures (6)
                </label>
                <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                  1-Click Test
                </span>
              </div>
              <div className="space-y-2">
                {sampleInvoices.map((sample) => {
                  const isSelected = selectedSample?.filename === sample.filename;
                  return (
                    <button
                      key={sample.filename}
                      onClick={() => handleSelectSample(sample)}
                      disabled={isProcessing}
                      className={`w-full text-left p-2.5 rounded-xl border transition-all ${
                        isSelected
                          ? 'bg-slate-800 border-emerald-500/60 shadow-lg shadow-emerald-950/20'
                          : 'bg-slate-900/60 border-slate-800/90 hover:bg-slate-800/50 hover:border-slate-700'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono text-xs font-bold text-white">
                          {sample.invoice_number}
                        </span>
                        <span
                          className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                            sample.is_clean
                              ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                              : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                          }`}
                        >
                          {sample.is_clean ? 'Clean' : 'Tampered'}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400 truncate">{sample.vendor}</p>
                      <p className="text-[10px] text-slate-500 mt-1 line-clamp-2 leading-relaxed">
                        {sample.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Optional Gemini API Key Box */}
            <div className="pt-2 border-t border-slate-800/80">
              <label className="text-xs font-semibold text-slate-400 block mb-1.5 flex items-center justify-between">
                <span>Gemini API Key (Optional)</span>
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              </label>
              <input
                type="password"
                placeholder="AIzaSy... (Leave blank for offline)"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 focus:border-emerald-500 rounded-lg px-3 py-1.5 text-xs text-white placeholder-slate-600 focus:outline-none transition-colors"
              />
              <p className="text-[10px] text-slate-500 mt-1 leading-normal">
                If omitted, runs 100% offline via local deterministic <code className="text-slate-400">pypdf</code> + regex parser.
              </p>
            </div>
          </div>

          {/* Footer note */}
          <div className="pt-4 border-t border-slate-800/80 text-[10px] text-slate-500 flex items-center justify-between">
            <span>LangGraph Engine</span>
            <span>Hugging Face Ready</span>
          </div>
        </aside>

        {/* Main Content Area */}
        <main className="flex-1 flex flex-col overflow-y-auto bg-slate-950 p-6 space-y-6">
          {activeTab === 'dashboard' ? (
            <>
              {/* TOP KPI STRIP */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {/* 1. Audit Verdict */}
                <div
                  className={`p-4 rounded-2xl border transition-all ${
                    report?.verdict === 'APPROVED'
                      ? 'bg-emerald-950/20 border-emerald-500/40'
                      : 'bg-rose-950/20 border-rose-500/40'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-400">Reconciliation Verdict</span>
                    {report?.verdict === 'APPROVED' ? (
                      <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                    ) : (
                      <AlertTriangle className="w-5 h-5 text-rose-400" />
                    )}
                  </div>
                  <div className="mt-2 flex items-baseline space-x-2">
                    <span
                      className={`text-2xl font-black tracking-tight ${
                        report?.verdict === 'APPROVED' ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {isProcessing ? 'AUDITING...' : report?.verdict || 'AWAITING FILE'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    {report?.verdict === 'APPROVED'
                      ? '100% PO & Tax Match'
                      : `${report?.discrepancies?.length || 0} Critical Discrepancy(ies)`}
                  </p>
                </div>

                {/* 2. Discrepancy Leakage */}
                <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-400">Financial Leakage Caught</span>
                    <TrendingDown className="w-5 h-5 text-amber-400" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-black tracking-tight text-white">
                      ₹{report?.total_discrepancy_amount ? report.total_discrepancy_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 }) : '0.00'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    {report?.total_discrepancy_amount > 0 ? 'Disputed & Payment Held' : 'Zero Overcharge Detected'}
                  </p>
                </div>

                {/* 3. Latency Metric */}
                <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-400">Audit Latency</span>
                    <Cpu className="w-5 h-5 text-cyan-400" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-black tracking-tight text-cyan-300">
                      {report?.telemetry?.latency_ms ? `${report.telemetry.latency_ms} ms` : '—'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">Full multimodal parse + ERP verification</p>
                </div>

                {/* 4. Active Engine Mode */}
                <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-400">Extraction Engine</span>
                    <Layers className="w-5 h-5 text-indigo-400" />
                  </div>
                  <div className="mt-2">
                    <span className="text-sm font-bold font-mono text-indigo-300 block truncate">
                      {report?.telemetry?.extraction_mode || 'local-deterministic-fallback'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">Zero math hallucination guarantee</p>
                </div>
              </div>

              {/* TWO-COLUMN AUDIT WORKSPACE */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 flex-1">
                {/* Left Column (5 Cols): Invoice Preview & Extracted Schema */}
                <div className="lg:col-span-5 flex flex-col space-y-4">
                  <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-4 flex-1 flex flex-col min-h-[460px]">
                    <div className="flex items-center justify-between pb-3 border-b border-slate-800 mb-3">
                      <div className="flex items-center space-x-2">
                        <FileText className="w-4 h-4 text-emerald-400" />
                        <span className="text-xs font-bold uppercase tracking-wider text-slate-300">
                          Invoice Document Preview
                        </span>
                      </div>
                      <span className="text-xs font-mono text-slate-400 truncate max-w-[200px]">
                        {currentFileName}
                      </span>
                    </div>

                    {currentFileUrl ? (
                      <div className="flex-1 bg-slate-950 rounded-xl overflow-hidden border border-slate-800/80 relative flex items-center justify-center">
                        {currentFileType.startsWith('image/') ? (
                          <img
                            src={currentFileUrl}
                            alt="Invoice Preview"
                            className="max-w-full max-h-[440px] object-contain"
                          />
                        ) : (
                          <iframe
                            src={`${currentFileUrl}#toolbar=0&navpanes=0`}
                            title="Invoice Preview"
                            className="w-full h-full min-h-[440px] border-0"
                          />
                        )}
                      </div>
                    ) : (
                      <div className="flex-1 flex flex-col items-center justify-center text-slate-600">
                        <FileText className="w-12 h-12 mb-2 stroke-[1.2]" />
                        <p className="text-xs">No invoice loaded</p>
                      </div>
                    )}
                  </div>

                  {/* Extracted JSON Inspector */}
                  <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-4">
                    <button
                      onClick={() => setShowJson(!showJson)}
                      className="w-full flex items-center justify-between text-xs font-semibold text-slate-400 hover:text-white"
                    >
                      <span className="flex items-center space-x-2">
                        <span>Extracted Normalized JSON Payload</span>
                        <span className="text-[10px] font-mono bg-slate-800 px-1.5 py-0.5 rounded text-slate-400">
                          Pydantic v2
                        </span>
                      </span>
                      {showJson ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                    </button>
                    {showJson && report?.extracted_data && (
                      <pre className="mt-3 p-3 bg-slate-950 rounded-xl border border-slate-800 text-[11px] font-mono text-emerald-400/90 overflow-x-auto max-h-60">
                        {JSON.stringify(report.extracted_data, null, 2)}
                      </pre>
                    )}
                  </div>
                </div>

                {/* Right Column (7 Cols): ERP Comparison Table, Audit Findings, & Dispute Notice */}
                <div className="lg:col-span-7 flex flex-col space-y-6">
                  {errorMessage && (
                    <div className="bg-rose-950/30 border border-rose-500/40 rounded-2xl p-4 flex items-start space-x-3">
                      <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
                      <div>
                        <h3 className="text-sm font-bold text-rose-300">Extraction / Audit Error</h3>
                        <p className="text-xs text-slate-300 mt-1">{errorMessage}</p>
                      </div>
                    </div>
                  )}
                  {/* Flagged Audit Findings */}
                  {report?.discrepancies && report.discrepancies.length > 0 ? (
                    <div className="bg-rose-950/20 border border-rose-500/30 rounded-2xl p-5 space-y-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <AlertTriangle className="w-5 h-5 text-rose-400" />
                          <h3 className="text-sm font-bold text-white">Flagged Audit Discrepancies ({report.discrepancies.length})</h3>
                        </div>
                        <span className="text-xs font-semibold bg-rose-500/20 text-rose-300 border border-rose-500/30 px-2.5 py-0.5 rounded-full">
                          Action Required
                        </span>
                      </div>

                      <div className="space-y-2 mt-2">
                        {report.discrepancies.map((disc, idx) => (
                          <div
                            key={idx}
                            className="bg-slate-900/90 border border-rose-500/20 p-3.5 rounded-xl space-y-2"
                          >
                            <div className="flex items-center justify-between">
                              <div className="flex items-center space-x-2">
                                <span className="text-xs font-mono font-bold text-rose-400">[{disc.issue_type}]</span>
                                {disc.item_ref && (
                                  <span className="text-xs font-medium text-slate-300 truncate max-w-xs">
                                    {disc.item_ref}
                                  </span>
                                )}
                              </div>
                              <span className="text-xs font-bold font-mono text-rose-400">
                                {disc.financial_impact > 0 ? `+₹${disc.financial_impact.toLocaleString('en-IN', { minimumFractionDigits: 2 })}` : 'Policy Hold'}
                              </span>
                            </div>
                            <p className="text-xs text-slate-300 leading-relaxed">{disc.message}</p>
                            <div className="grid grid-cols-2 gap-2 text-[11px] pt-1 border-t border-slate-800/80">
                              <div>
                                <span className="text-slate-500">Contracted / Expected: </span>
                                <span className="text-emerald-400 font-mono font-semibold">{disc.expected_value}</span>
                              </div>
                              <div>
                                <span className="text-slate-500">Invoice Billed: </span>
                                <span className="text-rose-400 font-mono font-semibold">{disc.actual_value}</span>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="bg-emerald-950/20 border border-emerald-500/30 rounded-2xl p-5 flex items-center space-x-3">
                      <CheckCircle2 className="w-6 h-6 text-emerald-400 shrink-0" />
                      <div>
                        <h3 className="text-sm font-bold text-white">Full Verification Passed</h3>
                        <p className="text-xs text-slate-300 mt-0.5">
                          Line items, quantities, contracted rates, and Indian statutory GST rates perfectly align with ERP Purchase Order.
                        </p>
                      </div>
                    </div>
                  )}

                  {/* Billed Items vs ERP PO Comparison Table */}
                  <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-5 space-y-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-2">
                        <Layers className="w-4 h-4 text-emerald-400" />
                        <h3 className="text-sm font-bold text-white">Line-Item Audit Table</h3>
                      </div>
                      <span className="text-xs font-mono text-slate-400">
                        PO Ref: <span className="text-white font-semibold">{report?.po_number || 'N/A'}</span>
                      </span>
                    </div>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-400">
                            <th className="pb-2 font-medium">Item Description</th>
                            <th className="pb-2 font-medium text-right">Qty</th>
                            <th className="pb-2 font-medium text-right">Unit Rate (₹)</th>
                            <th className="pb-2 font-medium text-right">GST %</th>
                            <th className="pb-2 font-medium text-right">Taxable (₹)</th>
                            <th className="pb-2 font-medium text-right">Total (₹)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/60 font-mono">
                          {report?.extracted_data?.line_items?.map((item, i) => (
                            <tr key={i} className="hover:bg-slate-800/40 transition-colors">
                              <td className="py-2.5 pr-2 font-sans text-slate-200">
                                {item.item_description}
                                {item.hsn_code && (
                                  <span className="block text-[10px] text-slate-500">HSN: {item.hsn_code}</span>
                                )}
                              </td>
                              <td className="py-2.5 text-right text-slate-300">{item.quantity}</td>
                              <td className="py-2.5 text-right text-slate-300">{item.unit_price.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                              <td className="py-2.5 text-right text-slate-300">{item.gst_rate}%</td>
                              <td className="py-2.5 text-right text-slate-300">{item.taxable_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                              <td className="py-2.5 text-right font-bold text-white">{item.total_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Auto-Drafted Vendor Dispute Email (Visible if Flagged) */}
                  {report?.dispute_draft && (
                    <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 space-y-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <FileText className="w-4 h-4 text-amber-400" />
                          <h3 className="text-sm font-bold text-white">Auto-Drafted Vendor Dispute Notice</h3>
                        </div>
                        <button
                          onClick={handleCopyDispute}
                          className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-semibold transition-all"
                        >
                          {copiedDispute ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                          <span>{copiedDispute ? 'Copied to Clipboard!' : 'Copy Dispute Letter'}</span>
                        </button>
                      </div>
                      <pre className="p-4 bg-slate-950 rounded-xl border border-slate-800 text-xs font-mono text-slate-300 whitespace-pre-wrap leading-relaxed max-h-64 overflow-y-auto">
                        {report.dispute_draft}
                      </pre>
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : (
            /* TAB 2: LIVE SQLITE ERP EXPLORER */
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-xl font-bold text-white flex items-center space-x-2">
                    <Database className="w-5 h-5 text-emerald-400" />
                    <span>Live SQLite ERP Database Explorer</span>
                  </h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Inspecting real-time relational tables from <code className="text-slate-300">data/erp.db</code>
                  </p>
                </div>

                <div className="flex items-center space-x-2">
                  <button
                    onClick={handleResetErpDb}
                    className="flex items-center space-x-1.5 bg-rose-950/40 hover:bg-rose-900/50 text-rose-300 text-xs font-medium px-3 py-2 rounded-xl border border-rose-500/30 transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Reset Demo DB</span>
                  </button>
                  <button
                    onClick={loadErpTables}
                    className="flex items-center space-x-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium px-3 py-2 rounded-xl border border-slate-700 transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Refresh DB</span>
                  </button>
                </div>
              </div>

              {/* Table Selector Pills */}
              <div className="flex space-x-2 border-b border-slate-800 pb-3">
                {[
                  { id: 'purchase_orders', label: 'Purchase Orders', count: erpData.purchase_orders.length },
                  { id: 'po_line_items', label: 'PO Line Items', count: erpData.po_line_items.length },
                  { id: 'processed_invoices', label: 'Processed Invoices Ledger', count: erpData.processed_invoices.length },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setSelectedErpTable(t.id)}
                    className={`px-3.5 py-2 rounded-xl text-xs font-medium transition-all ${
                      selectedErpTable === t.id
                        ? 'bg-emerald-600 text-white shadow'
                        : 'bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800'
                    }`}
                  >
                    {t.label} ({t.count})
                  </button>
                ))}
              </div>

              {/* Active Table Viewer */}
              <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-5 overflow-x-auto">
                {selectedErpTable === 'purchase_orders' && (
                  <table className="w-full text-left text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="pb-3 font-semibold">PO Number</th>
                        <th className="pb-3 font-semibold">Vendor Name</th>
                        <th className="pb-3 font-semibold">Vendor GSTIN</th>
                        <th className="pb-3 font-semibold">Issue Date</th>
                        <th className="pb-3 font-semibold">Status</th>
                        <th className="pb-3 font-semibold text-right">Taxable (₹)</th>
                        <th className="pb-3 font-semibold text-right">Tax (₹)</th>
                        <th className="pb-3 font-semibold text-right">Total Amount (₹)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {erpData.purchase_orders.map((po, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/30">
                          <td className="py-3 font-bold text-emerald-400">{po.po_number}</td>
                          <td className="py-3 font-sans text-slate-200">{po.vendor_name}</td>
                          <td className="py-3 text-slate-300">{po.vendor_gstin}</td>
                          <td className="py-3 text-slate-400">{po.issue_date}</td>
                          <td className="py-3">
                            <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 text-[10px] font-bold border border-emerald-500/20">
                              {po.status}
                            </span>
                          </td>
                          <td className="py-3 text-right text-slate-300">₹{po.total_taxable?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                          <td className="py-3 text-right text-slate-300">₹{po.total_tax?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                          <td className="py-3 text-right font-bold text-white">₹{po.total_amount?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}

                {selectedErpTable === 'po_line_items' && (
                  <table className="w-full text-left text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="pb-3 font-semibold">PO Number</th>
                        <th className="pb-3 font-semibold">Description</th>
                        <th className="pb-3 font-semibold">HSN Code</th>
                        <th className="pb-3 font-semibold text-right">Quantity</th>
                        <th className="pb-3 font-semibold text-right">Unit Rate (₹)</th>
                        <th className="pb-3 font-semibold text-right">GST %</th>
                        <th className="pb-3 font-semibold text-right">Taxable (₹)</th>
                        <th className="pb-3 font-semibold text-right">Total (₹)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {erpData.po_line_items.map((item, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/30">
                          <td className="py-3 font-bold text-cyan-400">{item.po_number}</td>
                          <td className="py-3 font-sans text-slate-200">{item.item_description}</td>
                          <td className="py-3 text-slate-400">{item.hsn_code}</td>
                          <td className="py-3 text-right text-slate-300">{item.quantity}</td>
                          <td className="py-3 text-right text-slate-300">₹{item.unit_price?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                          <td className="py-3 text-right text-slate-300">{item.gst_rate}%</td>
                          <td className="py-3 text-right text-slate-300">₹{item.taxable_amount?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                          <td className="py-3 text-right font-bold text-white">₹{item.total_amount?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}

                {selectedErpTable === 'processed_invoices' && (
                  <table className="w-full text-left text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="pb-3 font-semibold">Invoice No</th>
                        <th className="pb-3 font-semibold">PO Ref</th>
                        <th className="pb-3 font-semibold">GSTIN</th>
                        <th className="pb-3 font-semibold">Date</th>
                        <th className="pb-3 font-semibold text-right">Amount (₹)</th>
                        <th className="pb-3 font-semibold">Status</th>
                        <th className="pb-3 font-semibold">Processed At</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {erpData.processed_invoices.map((inv, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/30">
                          <td className="py-3 font-bold text-white">{inv.invoice_number}</td>
                          <td className="py-3 text-slate-300">{inv.po_number}</td>
                          <td className="py-3 text-slate-400">{inv.vendor_gstin}</td>
                          <td className="py-3 text-slate-400">{inv.invoice_date}</td>
                          <td className="py-3 text-right font-bold text-white">₹{inv.total_amount?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</td>
                          <td className="py-3">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                inv.reconciliation_status === 'APPROVED'
                                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                                  : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                              }`}
                            >
                              {inv.reconciliation_status}
                            </span>
                          </td>
                          <td className="py-3 text-slate-500 text-[11px]">{inv.processed_at}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
