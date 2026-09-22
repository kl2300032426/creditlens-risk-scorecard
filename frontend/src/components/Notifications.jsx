import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../lib/hooks";
import Icon from "./Icon";

function Notifications() {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const { data } = useApi("/api/assessments/summary");
  const s = data?.summary;
  const waiting = s?.by_recommendation?.review || 0;

  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  return (
    <div className="rel" ref={box}>
      <button className="icon-btn" onClick={() => setOpen(!open)} aria-label="Notifications" aria-expanded={open}>
        <Icon name="bell" size={19} />
        {waiting > 0 && <span className="dot" />}
      </button>
      {open && (
        <div className="popover" role="dialog" aria-label="Notifications">
          <h4>Notifications</h4>
          {waiting > 0 && (
            <div className="row">
              <span>{waiting} application{waiting > 1 ? "s" : ""} waiting for manual review</span>
              <Link to="/employee-predictions?recommendation=review" onClick={() => setOpen(false)}>View</Link>
            </div>
          )}
          {s?.recent?.[0] && (
            <div className="row">
              <span>Latest: {s.recent[0].customer_name}</span>
              <Link to={`/employee-predictions/${s.recent[0].id}`} onClick={() => setOpen(false)}>Open</Link>
            </div>
          )}
          {s && <div className="row"><span>Total assessments</span><b>{s.total}</b></div>}
          {s && waiting === 0 && !s.recent?.[0] && <div className="row"><span>You are all caught up.</span></div>}
        </div>
      )}
    </div>
  );
}

export default Notifications;
