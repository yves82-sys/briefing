// 브리핑 데이터 읽기: Upstash Redis(Vercel Storage)에서 가져와요.
// 연결 정보(KV_REST_API_URL/TOKEN)가 없으면 샘플 데이터를 보여줘요.
import { Redis } from "@upstash/redis";
import { SAMPLE } from "./sample";

function redis() {
  const url = process.env.KV_REST_API_URL;
  const token = process.env.KV_REST_API_TOKEN;
  if (!url || !token) return null;
  return new Redis({ url, token });
}

function parse(v) {
  if (!v) return null;
  return typeof v === "string" ? JSON.parse(v) : v;
}

export async function getBriefing(date) {
  const r = redis();
  if (!r) return SAMPLE;
  const d = date || (await r.get("briefing:latest"));
  if (!d) return null;
  return parse(await r.get(`briefing:${d}`));
}

export async function getDates(limit = 30) {
  const r = redis();
  if (!r) return [SAMPLE.date];
  const dates = await r.zrange("briefing:dates", 0, limit - 1, { rev: true });
  return dates || [];
}
