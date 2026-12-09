import Briefing from "./Briefing";
import { getBriefing, getDates } from "../lib/data";

export const dynamic = "force-dynamic";

export default async function Home() {
  const [b, dates] = await Promise.all([getBriefing(), getDates()]);
  if (!b) return <main className="wrap"><p className="empty">아직 만들어진 브리핑이 없어요.</p></main>;
  return <Briefing b={b} dates={dates} />;
}
