import { useCallback, useEffect, useState } from 'react'
import { api } from '@/shared/lib/api'
import { adminErrorMessage, fetchAdminPage, pageQuery } from './adminShared'

export function useAdminList<T>(path: string, params: Record<string, string | undefined>, page: number) {
  const query = pageQuery(page, params)
  const [rows, setRows] = useState<T[]>([])
  const [count, setCount] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoading(true)
      fetchAdminPage<T>(path, query)
        .then((data) => {
          if (!active) return
          setRows(data.results)
          setCount(data.count)
          setHasNext(data.next !== null)
          setError('')
        })
        .catch((cause: unknown) => {
          if (active) setError(adminErrorMessage(cause))
        })
        .finally(() => {
          if (active) setLoading(false)
        })
    })
    return () => {
      active = false
    }
  }, [path, query, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])

  return { rows, count, hasNext, loading, error, reload }
}

export function useLoadedList<T>(load: () => Promise<T[]>) {
  const [items, setItems] = useState<T[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoading(true)
      load()
        .then((rows) => {
          if (!active) return
          setItems(rows)
          setError('')
        })
        .catch((cause: unknown) => {
          if (active) setError(adminErrorMessage(cause))
        })
        .finally(() => {
          if (active) setLoading(false)
        })
    })
    return () => {
      active = false
    }
  }, [load, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])

  return { items, loading, error, reload }
}

export function useAdminRecord<T>(path: string) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (!path) return
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoading(true)
      api<T>(path, { guest: false })
        .then((record) => {
          if (!active) return
          setData(record)
          setError('')
        })
        .catch((cause: unknown) => {
          if (active) setError(adminErrorMessage(cause))
        })
        .finally(() => {
          if (active) setLoading(false)
        })
    })
    return () => {
      active = false
    }
  }, [path, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])

  return { data, loading, error, reload }
}
