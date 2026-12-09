import { useEffect, useState } from 'react'

export function useSiteFooterVisible() {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const footer = document.querySelector('[data-site-footer]')
    if (!footer || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting),
      { threshold: 0.01 },
    )
    observer.observe(footer)
    return () => observer.disconnect()
  }, [])

  return visible
}
