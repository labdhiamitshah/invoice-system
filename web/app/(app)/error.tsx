"use client";

export default function ErrorPage({ retry }: { error: Error; retry: () => void }) {
  return (
    <main className="page">
      <h1>The invoices could not be loaded</h1>
      <p>The invoice service may not be running. On your own computer, start it with <code>python dev.py</code>.</p>
      <div><button className="button" onClick={() => retry()}>Try again</button></div>
    </main>
  );
}
