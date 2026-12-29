"use client";

import { useState } from "react";
import { Icon } from "@/components/Icon";
import { login, restart } from "@/lib/api";

export default function Login() {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await login(password);
      restart("/");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <main>
        <div className="brand"><span><Icon name="file" size={18} /></span>Invoice review</div>
        <h1>Every invoice read, checked and explained</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          <button className="button" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
        </form>
        {error && <p role="alert" className="error">{error}</p>}
      </main>
      <div className="scene" aria-hidden="true">
        <div className="sheet">
          <div className="row"><b>Nilgiri Office Supplies</b><span>TAX INVOICE</span></div>
          <div className="row"><mark>29CCCCC0000C1ZG</mark><mark>NOS-2093</mark></div>
          <hr />
          <div className="row"><span>Office chair × 3</span><mark>₹13,500.00</mark></div>
          <div className="row"><span>Desk lamp × 5</span><mark>₹4,000.00</mark></div>
          <hr />
          <div className="row"><span>IGST 18%</span><mark>₹3,150.00</mark></div>
          <div className="row"><b>Total</b><mark className="bad">₹26,050.00</mark></div>
          <p><Icon name="alert" size={18} />Total should be ₹20,650.00</p>
        </div>
      </div>
    </div>
  );
}
