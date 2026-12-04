import { Bell, X } from "@phosphor-icons/react";
import { useCallback, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { useNarrative } from "../features/overview/Narrative";
import { dropOut, useExit, type Leave } from "../shared/ui/exitMotion";

const leave = (el: HTMLElement): Leave[] => [[el, dropOut]];

/** A notice that floats over the page each time the app is opened and stays until it is closed. It carries one sentence built only from
 * facts the server already sent. Closing it lasts until the app is opened again; moving between screens does not bring it back. */
export function NoticeBar() {
  const note = useNarrative();
  const [closed, setClosed] = useState(false);
  const ref = useRef<HTMLElement>(null);
  const hide = useCallback(() => setClosed(true), []);
  const dismiss = useExit(ref, hide, leave);
  if (!note || closed) return null;
  return (
    <section ref={ref} className="notice-bar" role="region" aria-label="Ledger notice">
      <Bell className="notice-ico" size={20} weight="fill" aria-hidden />
      <p className="brief">{note.text}</p>
      {note.issues && <Link className="card-link" to={{ pathname: "/overview", hash: "coverage" }}>See the timeline</Link>}
      <button type="button" className="icon-btn" aria-label="Dismiss notification" onClick={dismiss}><X size={16} aria-hidden /></button>
    </section>
  );
}
