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

const md = (d) => d.slice(5).replace("-", "/");

function LessonWeek({ label, w }) {
  return (
    <div className="lesson-week">
      <div className="label">
        {label} {md(w.start)}~{md(w.end)}
      </div>
      {w.lessons.map((l, i) => (
        <div key={i}>
          <b>{l.title}</b> <span className="src">{l.grade}</span>
        </div>
      ))}
    </div>
  );
}

const DEFAULT_FRONT = ["교육지원청", "지역 상권", "업종 트렌드", "주변 과학교육"];

function renderSection(s) {
  return (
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
  );
}

export default function Briefing({ b, dates }) {
  const total = (b.sections || []).reduce((n, s) => n + s.articles.length, 0);
  const m = b.marketing || {};
  const order = b.front_topics || DEFAULT_FRONT;
  const secs = b.sections || [];
  const front = order.map((t) => secs.find((s) => s.topic === t)).filter(Boolean);
  const rest = secs.filter((s) => !order.includes(s.topic));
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

      {b.marketing_todo?.length > 0 && (
        <section id="todo" className="card todo-card">
          <h2>
            ✅ 오늘의 마케팅 할 일{" "}
            <small>약 {b.marketing_todo.reduce((n, t) => n + (t.minutes || 0), 0)}분</small>
          </h2>
          {b.marketing_todo.map((t, i) => (
            <div key={i} className="todo-item">
              <div className="check">{i + 1}</div>
              <div>
                <b>{t.task}</b>
                <div className="src">
                  {t.channel} · {t.minutes}분
                </div>
                <p className="body small">{t.how}</p>
                <div className="why">왜 오늘? {t.why}</div>
              </div>
            </div>
          ))}
        </section>
      )}

      <nav className="chips">
        {b.marketing_todo?.length > 0 && <a href="#todo" className="chip">✅ 오늘 할 일</a>}
        {b.lessons && <a href="#lessons" className="chip">📚 수업 레퍼런스</a>}
        {m.reels_ideas?.length > 0 && <a href="#reels" className="chip">🎬 릴스 아이디어</a>}
        {b.schools && <a href="#schools" className="chip">🏫 우리 학생들 학교</a>}
        {front.map((s) => (
          <a key={s.topic} href={`#${sectionId(s.topic)}`} className="chip">
            {s.emoji} {s.topic} <span>{s.articles.length}</span>
          </a>
        ))}
        {b.supports && <a href="#supports" className="chip">📋 지원사업 <span>{b.supports.length}</span></a>}
        {rest.map((s) => (
          <a key={s.topic} href={`#${sectionId(s.topic)}`} className="chip">
            {s.emoji} {s.topic} <span>{s.articles.length}</span>
          </a>
        ))}
        <a href="#marketing" className="chip">📣 마케팅</a>
        <a href="#archive" className="chip">🗂 지난 브리핑</a>
      </nav>

      {b.lessons && (
        <section id="lessons" className="topic">
          <h2>📚 수업 맞춤 레퍼런스</h2>
          {(b.lessons.current || b.lessons.next) && (
            <div className="card">
              {b.lessons.current && <LessonWeek label="이번 수업" w={b.lessons.current} />}
              {b.lessons.next && <LessonWeek label="다음 수업" w={b.lessons.next} />}
            </div>
          )}
          {!b.lessons.next && <p className="empty">다음 수업계획안이 아직 없어요. 새 달 계획안을 넣어 주세요.</p>}
          {b.lessons.refs.map((v) => (
            <a key={v.id} className="card video" href={v.url} target="_blank" rel="noopener noreferrer">
              <img src={`https://i.ytimg.com/vi/${v.id}/mqdefault.jpg`} alt="" loading="lazy" />
              <div>
                <div className="label orange">{v.lesson}</div>
                <div className="vt">{v.title}</div>
                <div className="src">{[v.channel, v.views].filter(Boolean).join(" · ")}</div>
                <div className="why">{v.point}</div>
              </div>
            </a>
          ))}
          {b.lessons.insta_words?.length > 0 && (
            <p className="hint insta">인스타에서 찾아볼 검색어: {b.lessons.insta_words.join(", ")}</p>
          )}
        </section>
      )}

      {m.reels_ideas?.length > 0 && (
        <section id="reels" className="topic">
          <h2>🎬 오늘의 릴스 아이디어 {m.reels_ideas.length}개</h2>
          <p className="hint">{b.lessons?.current || b.lessons?.next ? "수업계획안에 맞춰 뽑았어요" : "요즘 뜨는 과학실험 영상을 참고했어요"}</p>
          {m.reels_ideas.map((r, i) => (
            <div key={i} className="card idea">
              <div className="num">{i + 1}</div>
              <div>
                <h3>{r.title}</h3>
                <p className="hook">“{r.hook}”</p>
                <p className="body small">{r.how}</p>
                {r.shots?.length > 0 && (
                  <ol className="steps">
                    {r.shots.map((s, j) => (
                      <li key={j}>{s}</li>
                    ))}
                  </ol>
                )}
                {r.caption && (
                  <div className="box caption">
                    <b>올릴 때 쓸 글</b>
                    <p>{r.caption}</p>
                    <p className="tags">{(r.hashtags || []).map((h) => (h.startsWith("#") ? h : "#" + h)).join(" ")}</p>
                  </div>
                )}
                <div className="src">수업 연결: {r.class_link}</div>
                {r.ref && (
                  <a className="link small" href={r.ref.url} target="_blank" rel="noopener noreferrer">
                    참고 영상: {r.ref.title} →
                  </a>
                )}
              </div>
            </div>
          ))}
        </section>
      )}

      {b.schools && (
        <section id="schools" className="topic">
          <h2>
            🏫 우리 학생들 학교 <small>{(b.schools.names || []).join(" · ")}</small>
          </h2>
          {b.schools.brief?.length > 0 && (
            <div className="card hero">
              <div className="label">교습소가 챙길 점</div>
              <ul className="summary">
                {b.schools.brief.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>
          )}
          <h3 className="sub">📅 학사일정 (앞으로 30일)</h3>
          {b.schools.schedule.length === 0 ? (
            <p className="empty">등록된 학사일정이 없어요.</p>
          ) : (
            <div className="card list sched">
              {b.schools.schedule.map((e, i) => (
                <div key={i} className="row">
                  <span className="date">{e.date.slice(5).replace("-", "/")}</span>
                  <b>{e.event}</b>
                  <span className="who">{e.schools.join(", ")}</span>
                </div>
              ))}
            </div>
          )}
          <h3 className="sub">📄 공지·가정통신문 (최근 7일)</h3>
          {b.schools.notices.length === 0 ? (
            <p className="empty">최근 7일 새 글이 없어요.</p>
          ) : (
            <div className="card list">
              {b.schools.notices.map((n, i) => (
                <a key={i} href={n.url} target="_blank" rel="noopener noreferrer" className="notice">
                  <div>
                    <b>{n.title}</b>
                    <div className="src">
                      {n.school} {n.board} · {n.date.slice(5).replace("-", "/")}
                    </div>
                  </div>
                </a>
              ))}
            </div>
          )}
        </section>
      )}

      {front.map(renderSection)}

      {b.supports && (
        <section id="supports" className="topic">
          <h2>📋 지원사업 공고 <small>마감 임박 순</small></h2>
          {b.supports.length === 0 && <p className="empty">오늘은 우리 교습소에 해당하는 새 공고가 없어요.</p>}
          {b.supports.length > 0 && (
            <div className="card list supports">
              {b.supports.map((s) => (
                <a key={s.id} href={s.url} target="_blank" rel="noopener noreferrer">
                  <span className={`dday${s.dday !== null && s.dday <= 7 ? " hot" : ""}`}>
                    {s.dday === null ? "상시" : s.dday === 0 ? "D-day" : `D-${s.dday}`}
                  </span>
                  <div>
                    <b>{s.title}</b>
                    <div className="src">
                      {s.org} · {s.period}
                    </div>
                    <div className="why">{s.reason}</div>
                  </div>
                </a>
              ))}
            </div>
          )}
        </section>
      )}

      {rest.map(renderSection)}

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
