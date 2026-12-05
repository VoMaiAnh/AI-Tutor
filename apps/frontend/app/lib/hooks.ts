"use client";

import { useEffect, useRef } from "react";
import type { DocumentSource } from "./types";

const POLL_INTERVAL_MS = 4000;

export function isProcessing(document: DocumentSource) {
  return document.status === "pending" || document.status === "processing";
}

/**
 * Call `refresh` every few seconds while any document is still being ingested,
 * and stop once all of them are completed or failed.
 */
export function usePollWhileProcessing(documents: DocumentSource[], refresh: () => Promise<void>) {
  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;
  const hasProcessing = documents.some(isProcessing);

  useEffect(() => {
    if (!hasProcessing) {
      return;
    }
    const timer = window.setInterval(() => {
      void refreshRef.current();
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [hasProcessing]);
}
