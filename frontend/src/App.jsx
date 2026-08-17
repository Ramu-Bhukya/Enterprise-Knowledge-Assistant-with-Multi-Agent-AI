import { useState } from "react";

const API_BASE = "http://localhost:8001";

function App() {
  const [file, setFile] = useState(null);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [uploading, setUploading] = useState(false);

  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState(null);

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setUploadStatus(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_BASE}/upload`, { method: "POST", body: formData });
      if (!res.ok) throw new Error("Upload failed");
      const data = await res.json();
      setUploadStatus(data.message);
    } catch (err) {
      setUploadStatus(`Error: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleAsk = async () => {
    if (!query.trim()) return;
    setAsking(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch(`${API_BASE}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      if (!res.ok) throw new Error("Ask failed");
      const data = await res.json();
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setAsking(false);
    }
  };

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", fontFamily: "sans-serif" }}>
      <h1 style={{ lineHeight: 1.3, marginBottom: 24 }}>Enterprise Knowledge Assistant</h1>

      <section style={{ marginBottom: 32, padding: 16, border: "1px solid #ddd", borderRadius: 8 }}>
        <h2 style={{ fontSize: 18 }}>Upload a document</h2>
        <input type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files[0])} />
        <button onClick={handleUpload} disabled={!file || uploading} style={{ marginLeft: 8, padding: "6px 14px" }}>
          {uploading ? "Uploading..." : "Upload"}
        </button>
        {uploadStatus && <p style={{ marginTop: 8, fontSize: 14 }}>{uploadStatus}</p>}
      </section>

      <section>
        <h2 style={{ fontSize: 18 }}>Ask a question</h2>
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask something about your documents..."
            style={{ padding: 8, flex: 1 }}
            onKeyDown={(e) => e.key === "Enter" && handleAsk()}
          />
          <button onClick={handleAsk} disabled={asking} style={{ padding: "8px 16px" }}>
            {asking ? "Thinking..." : "Ask"}
          </button>
        </div>

        {error && <p style={{ color: "red" }}>{error}</p>}

        {result && (
          <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 16 }}>
            <div style={{ fontSize: 12, color: "#666", marginBottom: 8 }}>
              Routed as: <strong>{result.route}</strong> · Chunks used: {result.chunks_used.join(", ")}
            </div>
            <div style={{ whiteSpace: "pre-wrap" }}>{result.answer}</div>
          </div>
        )}
      </section>
    </div>
  );
}

export default App;