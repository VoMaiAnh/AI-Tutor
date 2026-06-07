"use client";

import { useEffect, useState } from "react";
import { LockKeyhole, Network, Sparkles } from "lucide-react";
import { listDocuments } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { DocumentSource, MindmapGraph } from "../../lib/types";

const sampleGraph: MindmapGraph = {
  nodes: [
    { id: "topic", label: "Research Methods" },
    { id: "validity", label: "Validity" },
    { id: "sampling", label: "Sampling" },
    { id: "ethics", label: "Ethics" },
    { id: "analysis", label: "Analysis" },
  ],
  edges: [
    { id: "e1", source: "topic", target: "validity", label: "supports" },
    { id: "e2", source: "topic", target: "sampling", label: "depends on" },
    { id: "e3", source: "topic", target: "ethics", label: "requires" },
    { id: "e4", source: "validity", target: "analysis", label: "tested by" },
  ],
};

export default function MindmapsPage() {
  const auth = useAuth();
  const [documents, setDocuments] = useState<DocumentSource[]>([]);
  const [prompt, setPrompt] = useState("");

  useEffect(() => {
    if (auth.token) {
      listDocuments(auth.token).then(setDocuments).catch(() => setDocuments([]));
    }
  }, [auth.token]);

  return (
    <section className="workspace-page">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">Mindmaps</p>
          <h1>Map concepts across sources.</h1>
          <p>Frontend shell for graph-style concept maps with cited nodes and edges.</p>
        </div>
        <button className="button button-dark" disabled>
          <LockKeyhole size={17} />
          Backend pending
        </button>
      </div>

      <div className="mindmap-layout">
        <aside className="tool-config">
          <h2>Map setup</h2>
          <label>
            Concept prompt
            <input
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="e.g. compare validity types"
            />
          </label>
          <div className="mini-source-list">
            {documents.length > 0 ? (
              documents.slice(0, 6).map((document) => (
                <label key={document.id}>
                  <input type="checkbox" />
                  {document.title || document.filename || `Document ${document.id}`}
                </label>
              ))
            ) : (
              <p className="empty-copy">Upload sources to generate a real concept map.</p>
            )}
          </div>
        </aside>

        <div className="mindmap-canvas">
          <div className="mindmap-node node-main">
            <Sparkles size={18} />
            {sampleGraph.nodes[0].label}
          </div>
          <div className="mindmap-node node-a">{sampleGraph.nodes[1].label}</div>
          <div className="mindmap-node node-b">{sampleGraph.nodes[2].label}</div>
          <div className="mindmap-node node-c">{sampleGraph.nodes[3].label}</div>
          <div className="mindmap-node node-d">{sampleGraph.nodes[4].label}</div>
          <div className="mindmap-line line-a" />
          <div className="mindmap-line line-b" />
          <div className="mindmap-line line-c" />
          <div className="mindmap-line line-d" />
          <div className="mindmap-contract">
            <Network size={18} />
            <p>
              Future endpoint returns nodes, edges, labels, and citations for
              each relationship.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
