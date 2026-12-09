import { notFound } from "next/navigation";
import Briefing from "../../Briefing";
import { getBriefing, getDates } from "../../../lib/data";

export const dynamic = "force-dynamic";

export default async function ByDate({ params }) {
  const { date } = await params;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) notFound();
  const [b, dates] = await Promise.all([getBriefing(date), getDates()]);
  if (!b) notFound();
  return <Briefing b={b} dates={dates} />;
}
