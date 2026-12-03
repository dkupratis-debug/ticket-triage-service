export function routerBasename(base: string): string | undefined {
  if (base === '/' || base === '') {
    return undefined
  }
  return base.endsWith('/') ? base.slice(0, -1) : base
}
