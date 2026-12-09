// 브리핑 한 편을 휴대폰 화면에 맞게 보여주는 화면
const WEEK = "일월화수목금토";

function dateLabel(d) {
  const [y, m, day] = d.split("-").map(Number);
  const w = WEEK[new Date(Date.UTC(y, m - 1, day)).getUTCDay()];
  return `${m}월 ${day}일 (${w})`;
}

function sectionId(topic) {
  return "s-" + encodeURIComponent(topic).replace(/%/g, "");
}

export default function Briefing({ b, dates }) {
  const total = (b.sections || []).reduce((n, s) => n + s.articles.length, 0);
  const m = b.marketing || {};
  return (
    <main className="wrap">
      <header className="head">
        <div className="kicker">{b.title || "씽킹랩 데일리 브리핑"}</div>
        <h1>{dateLabel(b.date)}</h1>
        <div className="meta">뉴스 {total}건 · 마케팅 팁 · 추천 영상 {m.videos?.length || 0}개</div>
        {b.sample && <div className="badge">샘플 화면이에요 (실제 기사 아님)</div>}
      </header>

      <section className="card hero">
        <h2>오늘의 3줄 요약</h2>
        <ol className="summary">
          {(b.summary || []).map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
      </section>

      <nav className="chips">
        {(b.sections || []).map((s) => (
          <a key={s.topic} href={`#${sectionId(s.topic)}`} className="chip">
            {s.emoji} {s.topic} <span>{s.articles.length}</span>
          </a>
        ))}
        <a href="#marketing" className="chip">📣 마케팅</a>
        <a href="#archive" className="chip">🗂 지난 브리핑</a>
      </nav>

      {(b.sections || []).map((s) => (
        <section key={s.topic} id={sectionId(s.topic)} className="topic">
          <h2>
            {s.emoji} {s.topic}
          </h2>
          {s.articles.length === 0 && <p className="empty">오늘은 이 분야에 쓸 만한 새 기사가 없어요.</p>}
          {s.articles.map((a, i) => (
            <article key={i} className="card news">
              <h3>{a.title}</h3>
              <div className="src">
                {a.source} · {a.published}
              </div>
              <p className="body">{a.summary}</p>
              {a.points?.length > 0 && (
                <ul className="points">
                  {a.points.map((p, j) => (
                    <li key={j}>{p}</li>
                  ))}
                </ul>
              )}
              <div className="box impact">
                <b>원장님께 미치는 영향</b>
                <p>{a.impact}</p>
              </div>
              <div className="box todo">
                <b>오늘 해볼 일</b>
                <p>{a.todo}</p>
              </div>
              <a className="link" href={a.url} target="_blank" rel="noopener noreferrer">
                원문 보기 →
              </a>
            </article>
          ))}
        </section>
      ))}

      <section id="marketing" className="topic">
        <h2>📣 마케팅</h2>
        {m.tip && (
          <div className="card tip">
            <div className="label">오늘의 마케팅 팁</div>
            <h3>{m.tip.title}</h3>
            <p className="body">{m.tip.why}</p>
            <ol className="steps">
              {m.tip.steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          </div>
        )}

        <h3 className="sub">추천 유튜브 영상</h3>
        {(m.videos || []).length === 0 && <p className="empty">오늘은 추천할 영상을 찾지 못했어요.</p>}
        {(m.videos || []).map((v, i) => (
          <a key={i} className="card video" href={v.url} target="_blank" rel="noopener noreferrer">
            {v.id && <img src={`https://i.ytimg.com/vi/${v.id}/mqdefault.jpg`} alt="" loading="lazy" />}
            <div>
              <div className="vt">{v.title}</div>
              <div className="src">{v.channel}</div>
              {v.reason && <div className="why">{v.reason}</div>}
            </div>
          </a>
        ))}

        <h3 className="sub">참고할 채널</h3>
        <div className="card list">
          {(m.channels || []).map((c, i) => (
            <a key={i} href={c.url} target="_blank" rel="noopener noreferrer">
              <b>{c.name}</b>
              <span>{c.why}</span>
            </a>
          ))}
        </div>

        <h3 className="sub">사장님 필수 도구</h3>
        <div className="card list">
          {(m.tools || []).map((t, i) => (
            <a key={i} href={t.url} target="_blank" rel="noopener noreferrer">
              <b>{t.name}</b>
              <span>{t.why}</span>
            </a>
          ))}
        </div>
      </section>

      <section id="archive" className="topic">
        <h2>🗂 지난 브리핑 모아보기</h2>
        <div className="card list">
          {dates.map((d) => (
            <a key={d} href={`/d/${d}`} className={d === b.date ? "on" : ""}>
              <b>{dateLabel(d)}</b>
              <span>{d === b.date ? "지금 보는 중" : "보기 →"}</span>
            </a>
          ))}
        </div>
      </section>

      <footer className="foot">
        뉴스 요약은 AI가 원문을 바탕으로 만든 것이라 틀릴 수 있어요. 중요한 내용은 원문에서 꼭 확인하세요.
      </footer>
    </main>
  );
}
