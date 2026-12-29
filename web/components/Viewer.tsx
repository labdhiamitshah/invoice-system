"use client";

import { useState } from "react";
import { Icon } from "./Icon";
import { fieldLabel } from "@/lib/format";
import type { InvoiceRecord } from "@/lib/types";

/** The invoice picture, with a box over every value that was read. */
export function Viewer({ record, active, doubtful, alarmed, onPick }: { record: InvoiceRecord; active: string | null; doubtful: Set<string>; alarmed: Set<string>; onPick: (field: string) => void }) {
  const [page, setPage] = useState<{ width: number; height: number } | null>(null);
  const [zoom, setZoom] = useState(1);
  const measure = (img: HTMLImageElement) => setPage({ width: img.naturalWidth, height: img.naturalHeight });

  return (
    <section className="viewer" aria-label="Invoice picture">
      <div className="zoom">
        <button aria-label="Zoom out" disabled={zoom <= 1} onClick={() => setZoom(zoom - 0.5)}><Icon name="minus" /></button>
        <span>{zoom * 100}%</span>
        <button aria-label="Zoom in" disabled={zoom >= 3} onClick={() => setZoom(zoom + 0.5)}><Icon name="plus" /></button>
      </div>
      <div className="desk">
        <div className="paper" style={{ width: `${zoom * 100}%` }}>
          {/* eslint-disable-next-line @next/next/no-img-element -- private, one-off picture from the API */}
          <img
            src={`/api/invoices/${record.id}/page`}
            alt={`Uploaded invoice ${record.filename}`}
            ref={(img) => {
              if (img?.complete && img.naturalWidth && !page) measure(img);
            }}
            onLoad={(e) => measure(e.currentTarget)}
          />
          {page && Object.entries(record.sources).map(([field, { box: [left, top, right, bottom] }]) => (
            <button
              key={field}
              tabIndex={-1} // the fields themselves are reachable by keyboard
              title={fieldLabel(field)}
              aria-label={`Go to ${fieldLabel(field)}`}
              className={`box${alarmed.has(field) ? " alarmed" : doubtful.has(field) ? " doubtful" : ""}${field === active ? " active" : ""}`}
              onClick={() => onPick(field)}
              style={{
                left: `${(left / page.width) * 100}%`,
                top: `${(top / page.height) * 100}%`,
                width: `${((right - left) / page.width) * 100}%`,
                height: `${((bottom - top) / page.height) * 100}%`,
              }}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
