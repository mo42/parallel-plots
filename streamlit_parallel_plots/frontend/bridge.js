/* Connects parallel-plots to Streamlit's component protocol (v1, iframe).
 *
 * Streamlit sends `streamlit:render` with the Python arguments on every
 * rerun. The view is created once and kept: new data goes through
 * setItems, new options recreate the view with its current state, so
 * filters survive reruns. Selections go back as row positions. */
(function () {
  'use strict'

  const container = document.getElementById('plots')
  let view = null
  let itemsHash = null
  let optionsKey = null
  let rowOf = new Map() // item object -> row position in the DataFrame
  let lastSent = null
  let sendTimer = null
  let lastHeight = -1

  function post (type, data) {
    window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, '*')
  }

  function setHeight () {
    const height = Math.ceil(document.documentElement.getBoundingClientRect().height)
    if (height !== lastHeight) {
      lastHeight = height
      post('streamlit:setFrameHeight', { height })
    }
  }

  function send (selected, hasFilters) {
    const rows = hasFilters ? selected.map(item => rowOf.get(item)).filter(r => r !== undefined) : []
    const value = { selected: rows, hasFilters }
    const text = JSON.stringify(value)
    if (text === lastSent) return // no rerun for an unchanged selection
    lastSent = text
    post('streamlit:setComponentValue', { value, dataType: 'json' })
  }

  // Brushing and dragging change the selection many times a second; send
  // the result once the viewer pauses, so the app reruns once.
  function onChange (selected, { hasFilters }) {
    clearTimeout(sendTimer)
    sendTimer = setTimeout(() => send(selected, hasFilters), 250)
  }

  // The library sets its variables on .parallel-plots itself, so override
  // them with a rule of the same specificity that comes later.
  const themeStyle = document.head.appendChild(document.createElement('style'))

  function applyTheme (theme, use) {
    const on = !!(use && theme)
    document.body.classList.toggle('dark', on && theme.base === 'dark')
    const decls = []
    if (on && theme.textColor) decls.push(`--parallel-plots-text: ${theme.textColor};`)
    if (on && theme.primaryColor) decls.push(`--parallel-plots-accent: ${theme.primaryColor};`)
    if (on && theme.font) decls.push(`font-family: ${theme.font};`)
    themeStyle.textContent = decls.length ? `.parallel-plots { ${decls.join(' ')} }` : ''
  }

  function render (args, theme) {
    applyTheme(theme, args.use_theme !== false)

    let items = null
    if (args.items_hash !== itemsHash) {
      items = JSON.parse(args.items)
      rowOf = new Map(items.map((item, i) => [item, i]))
    }
    const key = JSON.stringify([args.options, args.describe])

    if (view && key === optionsKey) {
      if (items) view.setItems(items)
    } else {
      const state = view ? view.getState() : null
      const data = items || (view ? Array.from(rowOf.keys()) : [])
      if (view) view.destroy()
      const options = { ...(args.options || {}), onChange }
      if (args.describe) {
        const col = args.describe
        options.describe = (item, i) => (item[col] == null ? `#${i + 1}` : String(item[col]))
      }
      if (state) options.state = state
      view = createParallelPlots(container, data, options)
      optionsKey = key
    }
    itemsHash = args.items_hash
    setHeight()
  }

  window.addEventListener('message', event => {
    const msg = event.data
    if (!msg || msg.type !== 'streamlit:render') return
    try {
      render(msg.args || {}, msg.theme)
    } catch (err) {
      container.textContent = `parallel-plots: ${err.message}`
      setHeight()
      throw err
    }
  })

  // The view's height changes with its bands, legend and menus.
  new ResizeObserver(setHeight).observe(document.body)

  post('streamlit:componentReady', { apiVersion: 1 })
})()
