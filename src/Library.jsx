import React, { useEffect, useState } from 'react'
import { Film, UserRound } from 'lucide-react'

export function useLibrary(endpoint, params, enabled = true) {
  const url = '/api/' + endpoint + '?' + new URLSearchParams(params)
  const [response, setResponse] = useState({})
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const r = await fetch(url, { signal: controller.signal })
        if (!r.ok) throw Error()
        const data = await r.json()
        if (!controller.signal.aborted) setResponse({ ...data, url })
      } catch {
        if (!controller.signal.aborted) setResponse({ url, error: '读取失败，请确认 Python 服务已启动。' })
      }
    }, params.q ? 150 : 0)
    return () => { clearTimeout(timer); controller.abort() }
  }, [url, enabled])
  return response.url === url ? response : { pending: true, cloudReady: response.cloudReady, featured: response.featured }
}

export function Pager({ page, change, total, size }) {
  const pages = Math.ceil(total / size)
  if (!pages || pages < 2) return null
  return <div className="pager">
    <button disabled={!page} onClick={() => change(page - 1)}>上一页</button>
    <span>{page + 1} / {pages}</span>
    <button disabled={page + 1 >= pages} onClick={() => change(page + 1)}>下一页</button>
  </div>
}

export function Artwork({ item, role = false }) {
  const [failed, setFailed] = useState(false)
  const Icon = role ? UserRound : Film
  const url = role ? item.portrait : item.cover
  if (url && !failed) return <img loading="lazy" src={url} onError={() => setFailed(true)} alt=""/>
  return <span className="art-placeholder" style={{ '--tone': Math.abs(item.id * 47) % 110 + 175 }}>
    <Icon size={25}/><b>{role ? item.name : item.title}</b>
  </span>
}
