import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, Check, ChevronDown, ChevronRight, Dices, Flame, Heart,
  Leaf, Library, Orbit, RefreshCw, Search, SlidersHorizontal,
  Smile, Sparkles, Star, Telescope, X,
} from 'lucide-react'
import { Artwork, Pager, useLibrary } from './Library'
import CharacterPage from './CharacterPage'
import './style.css'

const moods = [
  ['治愈放松', Leaf, '#28b78c'], ['热血冒险', Flame, '#ff7652'],
  ['甜甜恋爱', Heart, '#fb6899'], ['悬疑烧脑', Orbit, '#9666ef'],
  ['轻松搞笑', Smile, '#eea429'],
]
const ideas = [
  '最近有点累，想看节奏慢一点的治愈日常',
  '想看像《孤独摇滚！》一样的青春音乐番',
  '来点有反转的悬疑推理，最好能一口气看完',
  '想看热血又励志的运动番',
  '想找一部画面漂亮的奇幻电影',
  '想看甜甜的校园恋爱，不要催泪',
]
const pages = { home: '首页', characters: '找角色', library: '番剧库', favorites: '我的收藏' }
const genres = ['治愈', '热血', '恋爱', '奇幻', '悬疑', '搞笑', '日常', '科幻', '校园', '冒险', '音乐', '战斗', '青春', '推理', '运动', '催泪']
const getPage = () => {
  const hash = location.hash.slice(1)
  return Object.hasOwn(pages, hash) ? hash : 'home'
}

function useSavedList(key) {
  const [list, setList] = useState(() => {
    try {
      const value = JSON.parse(localStorage.getItem(key))
      if (Array.isArray(value)) return value
    } catch { /* Storage may be disabled. */ }
    return []
  })
  function save(next) {
    setList(next)
    try { localStorage.setItem(key, JSON.stringify(next)) }
    catch { window.alert('浏览器无法保存数据，本次更改仅在当前页面生效。') }
  }
  return [list, save]
}

function Header({ page, go, search, onSearch, onProfile }) {
  const [value, setValue] = useState(search)
  const [focus, setFocus] = useState(false)
  useEffect(() => setValue(search), [search, page])
  const suggestions = useLibrary('anime', { q:value, limit:5 }, focus && !!value.trim()).items || []
  return <header>
    <div className="wrap bar">
      <a className="brand" href="#home" onClick={() => go('home')}>
        <img src="./logo.svg" alt="" />番遇<span>AniMatch</span>
      </a>
      <nav>{Object.entries(pages).map(([key, name]) =>
        <a href={'#'+key} key={key} aria-current={page === key ? 'page' : undefined}
          onClick={() => go(key)}>{name}</a>)}</nav>
      <form className="search" role="search" onSubmit={e => {
        e.preventDefault()
        setFocus(false)
        onSearch(value.trim())
        e.currentTarget.querySelector('input').blur()
      }} onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setFocus(false) }}>
        <button aria-label="搜索"><Search size={18}/></button>
        <input type="search" aria-label="搜索番剧" placeholder="搜索番剧…" value={value}
          onChange={e => { setValue(e.target.value); setFocus(true) }}
          onFocus={() => setFocus(true)} onKeyDown={e => { if (e.key === 'Escape') setFocus(false) }}/>
        {focus && value.trim() && <div className="matches">
          {suggestions.map(a => <button type="button" key={a.id} onClick={() => {
            setFocus(false)
            onSearch(a.title)
          }}>{a.cover && <img src={a.cover} alt=""/>}{a.title}</button>)}
          <button><Search size={16}/>查看全部搜索结果</button>
        </div>}
      </form>
      <button className="profile" onClick={onProfile} aria-label="个人偏好"><i/><ChevronDown size={16}/></button>
    </div>
  </header>
}

function Hero({ onRecommend, input, setInput }) {
  const field = useRef()
  const submit = e => {
    e.preventDefault()
    onRecommend(input.trim())
  }
  return <section className="hero">
    <div className="wrap">
      <h1>遇见你的下一部<span>本命番<svg viewBox="0 0 160 14" aria-hidden="true">
        <path d="M3 12Q64 -4 155 5Q159 6 157 9Q76 5 3 14Z" fill="#ffca58"/>
      </svg></span><i aria-hidden="true">✦</i></h1>
      <p>告诉我你的心情和喜好，让 AI 帮你找到此刻想看的番</p>
      <form className="composer" onSubmit={submit}>
        <textarea ref={field} aria-label="描述你的观影偏好" maxLength={240} value={input}
          placeholder="比如，想看一部画风清新、轻松治愈的日常番…"
          onChange={e => setInput(e.target.value)} onKeyDown={e => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e)
          }}/>
        <div>
          <button className="inspire" type="button" onClick={() => {
            const pool = ideas.filter(idea => idea !== input)
            setInput(pool[Math.floor(Math.random() * pool.length)])
            field.current.focus()
          }}><Dices size={18}/>随机灵感</button>
          <button className="primary"><Sparkles size={19} fill="white"/>AI 推荐</button>
        </div>
      </form>
      <div className="moods">
        {moods.map(([name, Icon, color]) => <button key={name}
          aria-pressed={input === name} onClick={() => { setInput(name); onRecommend(name) }}>
          <Icon color={color} fill={color + '24'} size={16} strokeWidth={2.4}/>{name}
        </button>)}
      </div>
    </div>
  </section>
}

function Cards({ items, favorites, toggle, open, reasons }) {
  return <div className="grid">{items.map(a => {
    const saved = favorites.includes(a.id)
    return <article key={a.id}>
      <button className="card" onClick={() => open(a)} aria-label={'查看' + a.title}>
        <div className="cover">
          <Artwork item={a}/>
          <div className="meta">
            <span title={a.id > 0 ? 'MyAnimeList 评分' : 'Bangumi 评分'}><Star size={14} fill="currentColor"/>{a.rating || '—'}</span>
            <span>{a.length}</span>
          </div>
        </div>
        <h3 title={a.title}>{a.title}</h3>
        <div className="tags">{a.tags.slice(0, 3).join('  ·  ')}</div>
        {reasons && <div className="why">{a.reason}</div>}
      </button>
      <button className={'save' + (saved ? ' saved' : '')} aria-pressed={saved}
        aria-label={(saved ? '取消收藏' : '收藏') + a.title} onClick={() => toggle(a.id)}>
        <Heart size={18} fill={saved ? 'currentColor' : 'none'}/>
      </button>
    </article>
  })}</div>
}

function Modal({ title, close, children }) {
  const ref = useRef()
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} aria-label={title} onCancel={close} onClick={e => {
    if (e.target === ref.current) close()
  }}>
    <div className="panel">
      <button aria-label="关闭" className="close" onClick={close}><X size={20}/></button>
      {children}
    </div>
  </dialog>
}

function Preferences({ preferences, save, close }) {
  const [current, set] = useState(preferences)
  return <Modal title="偏好设置" close={close}>
    <h2><SlidersHorizontal/>偏好设置</h2>
    <p>选择喜欢的类型，番遇会结合你的收藏调整推荐顺序。</p>
    <div className="filters">{genres.map(t => <button key={t} aria-pressed={current.includes(t)}
      onClick={() => set(current.includes(t) ? current.filter(x => x !== t) : [...current,t])}>{t}</button>)}</div>
    <div className="actions">
      <button onClick={() => set([])}>清空选择</button>
      <button className="primary" onClick={() => save(current)}><Check size={18}/>保存偏好</button>
    </div>
  </Modal>
}

function Detail({ anime: a, close, saved, toggle, similar, cast }) {
  const mal = a.id > 0
  const url = mal ? 'https://myanimelist.net/anime/'+a.id : 'https://bgm.tv/subject/'+a.bgm
  return <Modal title={a.title} close={close}>
    <div className="detail">
      <Artwork item={a}/>
      <div>
        <h2>{a.title}</h2>
        <p>{a.year || '未知'} 年 · {a.length}</p>
        <p className="rating"><Star size={16} fill="currentColor"/>{a.rating || '—'} <a href={url} target="_blank" rel="noreferrer">{mal ? 'MyAnimeList' : 'Bangumi'} ↗</a></p>
        <div className="labels">{a.tags.map(t => <span key={t}>{t}</span>)}</div>
      </div>
    </div>
    <p>{a.synopsis || '暂未收录简介'}</p>
    <button className="similar" onClick={cast}>查看登场角色<ChevronRight size={16}/></button>
    {a.reason && <div className="reason"><Sparkles size={17}/>{a.reason}</div>}
    <div className="actions">
      <button onClick={() => toggle(a.id)}><Heart size={18} color="#fa6688" fill={saved ? '#fa6688' : 'none'}/>{saved ? '已收藏' : '加入收藏'}</button>
      <button className="primary" onClick={similar}>找相似番<ArrowRight size={17}/></button>
    </div>
  </Modal>
}

function App() {
  const [favorites, saveFavorites] = useSavedList('animatch.favorites')
  const [prefs, savePrefs] = useSavedList('animatch.preferences')
  const [profile, setProfile] = useState(favorites)
  const [page, setPage] = useState(getPage)
  const [input, setInput] = useState('')
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [genre, setGenre] = useState('')
  const [batch, setBatch] = useState(0)
  const [number, setNumber] = useState(0)
  const [pictured, setPictured] = useState(false)
  const [subject, setSubject] = useState(null)
  const [modal, open] = useState(null)
  const [notice, setNotice] = useState('')
  const timer = useRef()
  const results = useRef()
  const home = page === 'home'
  const library = page === 'library'

  function toast(message) {
    clearTimeout(timer.current)
    setNotice(message)
    timer.current = setTimeout(() => setNotice(''), 1600)
  }
  function toggle(id) {
    const saved = favorites.includes(id)
    saveFavorites(saved ? favorites.filter(x => x !== id) : [id, ...favorites])
    toast(saved ? '已取消收藏' : '已加入我的收藏')
  }
  function go(target, text = '') {
    setPage(target)
    setNumber(0)
    setPictured(false)
    setSubject(null)
    setSearch(text)
    setGenre('')
    setQuery('')
    setInput('')
    setBatch(0)
    setProfile(favorites)
    location.hash = target
    window.scrollTo(0, 0)
  }
  useEffect(() => {
    function handle() { if (getPage() !== page) go(getPage()) }
    window.addEventListener('hashchange', handle)
    return () => window.removeEventListener('hashchange', handle)
  }, [page, favorites])

  function match(text) {
    setProfile(favorites)
    setBatch(0)
    setQuery(text)
    if (!text) toast('已根据你的偏好和收藏推荐')
    requestAnimationFrame(() => results.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }
  const [ranked, setRanked] = useState([])
  const [status, setStatus] = useState('')
  useEffect(() => {
    if (!home) return
    const controller = new AbortController()
    setStatus('正在匹配番剧…')
    fetch('/api/recommend', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, favorites: profile, preferences: prefs }),
      signal: controller.signal,
    }).then(async response => {
      if (!response.ok) throw Error()
      const rows = await response.json()
      if (!controller.signal.aborted) {
        setRanked(rows)
        setStatus('')
      }
    }).catch(() => {
      if (!controller.signal.aborted) setStatus('未连接到 Python 服务，请运行 python app.py 后刷新。')
    })
    return () => controller.abort()
  }, [home, query, profile, prefs])
  const count = Math.min(6, ranked.length)
  const list = useLibrary('anime', { q: search, genre, limit:24, offset:number*24, pictured:Number(pictured),
    ...(library ? {} : { ids:favorites.join(',') }) }, library || page === 'favorites')
  useEffect(() => {
    if (number && list.total <= number * 24) setNumber(number - 1)
  }, [list.total, number])
  const items = home ? Array.from({ length: count }, (_, i) => ranked[(batch*6+i) % ranked.length]) : list.items || []
  async function showAnime(id) {
    try {
      const response = await fetch('/api/anime?ids=' + id)
      const data = await response.json()
      if (!data.items?.length) throw Error()
      open(data.items[0])
    } catch { toast('暂时无法读取番剧信息') }
  }
  const title = home ? query ? '推荐结果' : '为你推荐' : search ? '搜索结果' : pages[page]
  const Icon = home ? Sparkles : library ? Library : Heart

  return <>
    <Header page={page} go={go} search={search} onSearch={text => go('library',text)} onProfile={() => open('prefs')}/>
    <main>
      {home && <Hero input={input} setInput={setInput} onRecommend={match}/>}
      {page === 'characters' ? <CharacterPage key={subject?.id || 0} showAnime={showAnime} subject={subject} clearSubject={() => setSubject(null)}/> :
      <section className="wrap listing" ref={results}>
        <div className="row">
          <h2><Icon fill={home ? '#5275ff' : 'none'}/>{title}{!home && <small>{list.total?.toLocaleString()}</small>}</h2>
          {library && <label className="has-image"><input type="checkbox" checked={pictured}
            onChange={e => {setPictured(e.target.checked);setNumber(0)}}/>仅看有封面的番剧</label>}
          {home && <div className="tools">
            <button onClick={() => open('prefs')}><SlidersHorizontal size={17}/>偏好设置</button>
            {ranked.length > 6 && <button onClick={() => { setBatch(batch+1); setProfile(favorites) }}><RefreshCw size={17}/>换一批</button>}
          </div>}
        </div>
        {(query || search) && <button className="query" onClick={() => go(page)}>{query || search}<X size={15}/></button>}
        {!home && <div className="filters">{['', ...genres].map(t => <button key={t} aria-pressed={t === genre} onClick={() => { setGenre(t); setNumber(0) }}>{t || '全部'}</button>)}</div>}
        {(home ? status : list.pending || list.error) ? <div className="empty" role="status">{home ? status : list.error || '正在读取…'}</div> :
          items.length ? <Cards items={items} favorites={favorites} toggle={toggle} open={open} reasons={!!query}/> :
          <div className="empty"><Telescope size={38}/>
            <h3>{page === 'favorites' && !favorites.length ? '还没有收藏的番剧' : '没有找到符合条件的番剧'}</h3>
            <button onClick={() => go('library')}>浏览全部番剧<ChevronRight size={16}/></button>
          </div>}
        {home && items.length > 0 && <button className="more" onClick={() => go('library')}>探索番剧库<ChevronRight size={16}/></button>}
        {!home && <Pager page={number} total={list.total} size={24} change={n => { setNumber(n); window.scrollTo(0,0) }}/>}
      </section>}
    </main>
    <footer>番遇 AniMatch　·　数据与图片来自 Bangumi 和 MyAnimeList</footer>
    {modal === 'prefs' ? <Preferences preferences={prefs} close={() => open(null)}
      save={list => { savePrefs(list); setProfile(favorites); setBatch(0); open(null); toast('已更新推荐偏好') }}/> :
      modal && <Detail anime={modal} saved={favorites.includes(modal.id)} close={() => open(null)}
        cast={() => { open(null); go('characters'); setSubject(modal) }}
        toggle={toggle} similar={() => {
          const text = '想看类似《' + modal.title + '》的番'
          open(null)
          if (!home) go('home')
          setInput(text)
          match(text)
        }}/>}
    {notice && !modal && <div className="toast" role="status">{notice}</div>}
  </>
}

createRoot(document.getElementById('root')).render(<App/>)
