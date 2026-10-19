import { useState } from "react";
import { AppTile, CircuitLoader, LogoAnimated, LogoMark, Wordmark } from "../components/Logo";
import { Card } from "../components/Race";

const TILES: [number, number, string][] = [[110, 28, "512"], [56, 15, "180"], [32, 9, "32"], [16, 4, "16"]];
const MARKS = [96, 64, 40, 24, 16];

/** Brand reference: the Circuit A logo, icon sizes, lockups and loader. */
export function BrandPage() {
  const [replay, setReplay] = useState(0);

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Brand</h1>
          <p className="muted">Circuit A: a fictional circuit drawn as a letter A, with a start line and a car that keeps lapping.</p>
        </div>
      </div>

      <Card className="brand-hero">
        <div className="row" style={{ gap: 28, justifyContent: "center" }}>
          <LogoAnimated key={replay} size={190} />
          <div className="stack" style={{ gap: 10 }}>
            <div className="lock lock-xl">
              <Wordmark />
            </div>
            <p className="muted">Find the fastest way to the flag.</p>
            <p className="lbl">Intro: circuit draws from the start line, the line pops, a car laps</p>
            <div>
              <button type="button" className="btn" onClick={() => setReplay((n) => n + 1)}>Replay animation</button>
            </div>
          </div>
        </div>
      </Card>

      <div className="g2">
        <Card title="App icon and favicon">
          <div className="row" style={{ alignItems: "flex-end" }}>
            {TILES.map(([size, radius]) => <AppTile key={size} size={size} radius={radius} />)}
          </div>
          <p className="lbl">{TILES.map((t) => t[2]).join(" · ")} px</p>
        </Card>

        <Card title="Mark sizes">
          <div className="row" style={{ alignItems: "flex-end", gap: 20 }}>
            {MARKS.map((z) => (
              <div key={z} className="ldr" style={{ padding: 0 }}>
                <LogoMark size={z} />
                <span className="lbl">{z}</span>
              </div>
            ))}
          </div>
          <p className="lbl">Full colour, minimum 16 px</p>
        </Card>

        <Card title="Lockups">
          <div className="lock lock-panel">
            <LogoMark size={36} />
            <span><Wordmark /></span>
          </div>
          <div className="tile lock lock-panel lock-gold">
            <LogoMark size={36} mono />
            <span>ApexStrategy AI</span>
          </div>
        </Card>

        <Card title="Loader">
          <div className="row" style={{ gap: 36, justifyContent: "center", flex: 1 }}>
            <CircuitLoader size={88} label="Simulating strategy…" />
            <CircuitLoader size={32} label="Button size" />
          </div>
          <p className="muted small">Used wherever the app waits on the API: page loads, predictions, simulations.</p>
        </Card>
      </div>

      <Card title="Where the logo is used">
        <div className="tw">
          <table>
            <thead><tr><th>Item</th><th>Where</th></tr></thead>
            <tbody>
              <tr><td>Mark and wordmark</td><td className="wrap">Top bar on every screen; select it to return to the landing page</td></tr>
              <tr><td>Animated logo</td><td className="wrap">Opening splash, landing page, this page</td></tr>
              <tr><td>Loader</td><td className="wrap">Every loading state that waits on the API</td></tr>
              <tr><td>App icon</td><td className="wrap">Browser tab and home-screen icon</td></tr>
            </tbody>
          </table>
        </div>
        <p className="note">
          Gold to pale gold on navy. Keep clear space around the mark equal to the width of the track, and do not stretch,
          rotate or recolour it.
        </p>
      </Card>
    </div>
  );
}
