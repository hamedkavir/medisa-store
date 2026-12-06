export type ClassDictionary = Record<string, boolean | null | undefined>

export type ClassValue =
  | string
  | number
  | false
  | null
  | undefined
  | ClassDictionary
  | ClassValue[]

function collectClasses(value: ClassValue, classes: string[]): void {
  if (value === null || value === undefined || value === false) return

  if (typeof value === 'string' || typeof value === 'number') {
    const text = String(value).trim()
    if (text) classes.push(text)
    return
  }

  if (Array.isArray(value)) {
    for (const item of value) collectClasses(item, classes)
    return
  }

  for (const [className, enabled] of Object.entries(value)) {
    if (enabled) classes.push(className)
  }
}

export function cn(...values: ClassValue[]): string {
  const classes: string[] = []
  for (const value of values) collectClasses(value, classes)
  return classes.join(' ')
}
