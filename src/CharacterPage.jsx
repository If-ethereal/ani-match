import React, { useEffect, useRef, useState } from 'react'
import { ArrowRight, ImagePlus, LoaderCircle, Sparkles, Users, X } from 'lucide-react'
import { Artwork, Pager, useLibrary } from './Library'
import './characters.css'

const prompts = ['像芙莉莲一样', '白发蓝眼的老师', '外冷内热的剑士']
const formats = ['image/jpeg', 'image/png', 'image/webp']

export default function CharacterPage({ showAnime, subject, clearSubject }) {
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(0)
  const [reference, setReference] = useState(null)
  const [pictured, setPictured] = useState(false)
  const library = useLibrary('characters', { q:filter, offset:page*18, limit:18, pictured:Number(pictured),
    ...(subject ? {anime: subject.id} : {}) })
  const ready = library.cloudReady
  const [text, setText] = useState('')
  const [photo, setPhoto] = useState(null)
  const [cloud, setCloud] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const input = useRef()
  const results = useRef()
  const [preview, setPreview] = useState('')

  useEffect(() => {
    if (!photo) { setPreview(''); return }
    const url = URL.createObjectURL(photo)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [photo])

  function attach(file) {
    if (!file || busy) return
    setCloud(false)
    setResult(null)
    setPhoto(null)
    if (!formats.includes(file.type)) return setError('请选择 JPG、PNG 或 WebP 图片。')
    if (file.size > 8 * 1024 * 1024) return setError('请选择不超过 8 MB 的图片。')
    setPhoto(file)
    setError('')
  }

  function reset() {
    setReference(null)
    setText('')
    setPhoto(null)
    setCloud(false)
    setResult(null)
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    if (busy) return
    if (!text.trim() && !photo) return setError('请输入角色名、特征或添加一张图片。')
    const form = new FormData()
    form.set('text', text.trim())
    form.set('cloud', String(cloud))
    if (reference) form.set('role_id', String(reference))
    if (photo) form.set('image', photo)
    setCloud(false)
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const response = await fetch('/api/characters/match', {
        method: 'POST', body: form, headers: { 'X-AniMatch': '1' },
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || '匹配失败，请稍后重试。')
      setResult(data)
      requestAnimationFrame(() => results.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
    } catch (err) {
      setError(err instanceof TypeError ? '无法连接本地服务，请确认 Python 正在运行。' : err.message)
    } finally { setBusy(false) }
  }

  function choose(name, id) {
    reset()
    setReference(id)
    setText(name)
    window.scrollTo({ top: 0, behavior: 'smooth' })
    input.current?.focus({ preventScroll: true })
  }

  const cards = result ? result.items : library.characters || []
  return <>
    <section className="character-hero">
      <div className="wrap">
        <div className="character-form">
          <h1>寻找<span>相似角色<svg viewBox="0 0 160 14" aria-hidden="true">
            <path d="M3 12Q64 -4 155 5Q159 6 157 9Q76 5 3 14Z" fill="#ffca58"/>
          </svg></span><i aria-hidden="true">✦</i></h1>
          <p>告诉我角色的名字、外貌或性格，也可以直接上传角色图。</p>
          <form className="composer" onSubmit={submit}
            onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); attach(e.dataTransfer.files[0]) }}
            onPaste={e => { if (e.clipboardData.files.length) { e.preventDefault(); attach(e.clipboardData.files[0]) } }}>
            <div className="character-input">
              {preview && <div className="preview"><img src={preview} alt="待匹配角色"/>
                <button type="button" aria-label="移除图片" disabled={busy}
                  onClick={() => { setCloud(false); setPhoto(null); setResult(null); setError('') }}><X size={14}/></button></div>}
              <textarea ref={input} aria-label="角色名或特征" value={text} maxLength={300} disabled={busy}
                onChange={e => { setText(e.target.value); setReference(null); setError(''); setResult(null) }}
                onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e) }}
                placeholder={photo ? '还可以补充偏好的性格、身份等…' : '比如，粉色长发、有点社恐的吉他手…'}/>
            </div>
            <div className="character-actions">
              <label className="attach"><ImagePlus size={19}/>{photo ? '换图片' : '上传图片'}
                <input type="file" accept={formats.join(',')} disabled={busy} aria-label="上传角色图片"
                  onChange={e => { attach(e.target.files[0]); e.target.value = '' }}/>
              </label>
              <button className="primary" disabled={busy}>
                {busy ? <LoaderCircle className="spin" size={18}/> : <Sparkles size={18} fill="white"/>}
                {busy ? '匹配中…' : '找相似角色'}
              </button>
            </div>
          </form>
          <div className="cloud-option">
            <label><input type="checkbox" checked={cloud} disabled={busy || !ready}
              onChange={e => { setCloud(e.target.checked); setError('') }}/>本次使用 DeepSeek Flash</label>
            {!ready && <details><summary>如何启用？</summary>
              <p>在项目根目录复制 .env.example 为 .env，填入 DEEPSEEK_API_KEY 后重启 Python 服务。</p>
            </details>}
          </div>
          <div className="privacy">{cloud ? '提交将向 DeepSeek 发送本次描述和图片，可能产生 API 费用。'
            : '默认仅在本机处理 · 支持拖入或粘贴单人图，最大 8 MB'}</div>
          {error && <p role="alert">{error}</p>}
          <div className="examples">{prompts.map(s => <button key={s} disabled={busy} onClick={() => choose(s)}>{s}</button>)}</div>
        </div>
        <div className="photo-stack" aria-hidden="true">
          {['52%', '79%', '100%'].map((position, i) => {
            const src = library.featured?.[i]
            return <img key={position} src={src || '/summer.png'} alt=""
              style={src ? undefined : { objectPosition: position }}/>
          })}
          <b>✦</b><i>✦</i>
        </div>
      </div>
    </section>
    <section ref={results} className="wrap listing">
      <div className="row">
        <h2><Users/>{result ? '相似角色' : '角色图鉴'}<small>{result ? cards.length : library.total?.toLocaleString()}</small></h2>
        {!result && <input className="search role-search" type="search" value={filter} aria-label="搜索角色或番名" placeholder="搜索角色或番名"
          onChange={e => {setPage(0);setFilter(e.target.value)}}/>}
        {result && <button className="reset" onClick={reset}><X size={16}/>清空重选</button>}
      </div>
      {!result && subject && <button className="query" onClick={clearSubject}>{subject.title} · 登场角色<X size={15}/></button>}
      {!result && <label className="has-image with-photo"><input type="checkbox" checked={pictured}
        onChange={e => {setPictured(e.target.checked);setPage(0)}}/>仅看已收录头像的角色</label>}
      {!result && !cards.length && <div className="empty" role="status">{library.error || (library.pending ? '正在读取…' : '暂无匹配角色')}</div>}
      {result && <div className="explain" role="status">
        <strong>{result.cloud ? 'DeepSeek Flash + 本地匹配' : '本地匹配'}</strong>
        {result.reference && <span>参考角色「{result.reference}」 · 已排除本人</span>}
        {result.topics && <span>角色特征不足，参考作品与题材</span>}
        {result.image && <span>比较头像配色与轮廓</span>}
        {result.tags.length > 0 && <span>特征 · {result.tags.join('、')}</span>}
        {result.exclude.length > 0 && <span>排除 · {result.exclude.join('、')}</span>}
      </div>}
      {!!result && !cards.length && <div className="empty"><h3>还没有找到匹配的角色</h3>
        <p>试试更具体的发色、性格或角色名。</p></div>}
      <div className="grid people">
        {cards.map(c => <article key={c.id}>
          <button className="card" aria-label={'查看' + c.name + '的番剧'} onClick={() => showAnime(c.anime_id)}>
            <div className="cover"><Artwork item={c} role/></div>
            <h3 title={c.name}>{c.name}</h3>
            <div className="origin">{c.anime_title}</div>
          </button>
          <div className="traits">{c.hits?.length ? c.hits.slice(0,3).map(t => <span className="hit" key={t}>{t}</span>)
            : [...c.traits, ...c.appearance].slice(0,3).map(t => <span key={t}>{t}</span>)}</div>
          <button className="similar" disabled={busy} onClick={() => choose(c.name,c.id)}>以此为参考<ArrowRight size={14}/></button>
        </article>)}
      </div>
      {!result && <Pager page={page} total={library.total} size={18}
        change={n => {setPage(n); results.current.scrollIntoView()}}/>}
    </section>
  </>
}
