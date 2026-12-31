import { useEffect, useRef } from 'react'
import worldMapUrl from './assets/world-map.png'

const IMAGE_WIDTH = 1672
const IMAGE_HEIGHT = 941
const TRAIL_LIFETIME = 1600
const ARRIVAL_FADE = 560
const DPR_LIMIT = 2
const HISTORY_GAP = 5
const WRAP_GAP = IMAGE_WIDTH * 0.42
const DEFAULT_SEED = 20260624

type Point = {
  x: number
  y: number
}

type SamplePoint = Point & {
  distance: number
}

type Port = Point & {
  name: string
}

type RouteConfig = {
  id: string
  start: string
  end: string
  crossesBoundary?: boolean
  duration: number
  waypoints: Point[]
}

type Route = RouteConfig & {
  points: Point[]
  samples: SamplePoint[]
  length: number
}

type ShipState = {
  id: number
  route: Route | null
  direction: 1 | -1
  startAt: number
  duration: number
  opacity: number
  history: Array<Point & { time: number }>
  position: Point
  angle: number
}

const ports: Port[] = [
  { name: 'Shanghai', x: 0.76548, y: 0.466623 },
  { name: 'Tokyo', x: 0.819717, y: 0.417196 },
  { name: 'Singapore', x: 0.719436, y: 0.624197 },
  { name: 'Rotterdam', x: 0.462999, y: 0.327677 },
  { name: 'Los Angeles', x: 0.135202, y: 0.461439 },
  { name: 'New York', x: 0.273567, y: 0.402294 },
  { name: 'Dubai', x: 0.61007, y: 0.521398 },
  { name: 'Sydney', x: 0.860812, y: 0.825858 },
  { name: 'Cape Town', x: 0.496998, y: 0.795651 },
  { name: 'Santos', x: 0.330362, y: 0.754346 },
]

const routeConfigs: RouteConfig[] = [
  {
    id: 'tokyo-los-angeles',
    start: 'Tokyo',
    end: 'Los Angeles',
    crossesBoundary: true,
    duration: 6400,
    waypoints: [
      { x: 0.94, y: 0.36 },
      { x: 1.06, y: 0.38 },
    ],
  },
  {
    id: 'shanghai-singapore',
    start: 'Shanghai',
    end: 'Singapore',
    duration: 4500,
    waypoints: [
      { x: 0.79, y: 0.47 },
      { x: 0.78, y: 0.54 },
    ],
  },
  {
    id: 'tokyo-singapore',
    start: 'Tokyo',
    end: 'Singapore',
    duration: 5000,
    waypoints: [
      { x: 0.86, y: 0.48 },
      { x: 0.82, y: 0.58 },
    ],
  },
  {
    id: 'singapore-sydney',
    start: 'Singapore',
    end: 'Sydney',
    duration: 5200,
    waypoints: [
      { x: 0.77, y: 0.67 },
      { x: 0.89, y: 0.74 },
    ],
  },
  {
    id: 'singapore-dubai',
    start: 'Singapore',
    end: 'Dubai',
    duration: 5400,
    waypoints: [
      { x: 0.7, y: 0.67 },
      { x: 0.63, y: 0.65 },
      { x: 0.58, y: 0.57 },
    ],
  },
  {
    id: 'dubai-cape-town',
    start: 'Dubai',
    end: 'Cape Town',
    duration: 6200,
    waypoints: [
      { x: 0.61, y: 0.55 },
      { x: 0.59, y: 0.63 },
      { x: 0.56, y: 0.72 },
      { x: 0.525, y: 0.79 },
    ],
  },
  {
    id: 'cape-town-santos',
    start: 'Cape Town',
    end: 'Santos',
    duration: 5800,
    waypoints: [
      { x: 0.47, y: 0.81 },
      { x: 0.39, y: 0.73 },
    ],
  },
  {
    id: 'santos-new-york',
    start: 'Santos',
    end: 'New York',
    duration: 5600,
    waypoints: [
      { x: 0.35, y: 0.66 },
      { x: 0.29, y: 0.5 },
      { x: 0.25, y: 0.43 },
    ],
  },
  {
    id: 'new-york-rotterdam',
    start: 'New York',
    end: 'Rotterdam',
    duration: 5200,
    waypoints: [
      { x: 0.31, y: 0.33 },
      { x: 0.4, y: 0.285 },
      { x: 0.47, y: 0.305 },
      { x: 0.45, y: 0.31 },
    ],
  },
  {
    id: 'rotterdam-dubai',
    start: 'Rotterdam',
    end: 'Dubai',
    duration: 7200,
    waypoints: [
      { x: 0.45, y: 0.31 },
      { x: 0.45, y: 0.3 },
      { x: 0.39, y: 0.42 },
      { x: 0.38, y: 0.62 },
      { x: 0.44, y: 0.78 },
      { x: 0.54, y: 0.78 },
      { x: 0.6, y: 0.66 },
      { x: 0.62, y: 0.56 },
    ],
  },
]

const portMap = new Map(ports.map((port) => [port.name, port]))

export function ShippingBackground() {
  const frameRef = useRef<HTMLDivElement | null>(null)
  const imageRef = useRef<HTMLImageElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const frame = frameRef.current
    const image = imageRef.current
    if (!canvas || !frame || !image) return undefined

    const ctx = canvas.getContext('2d')
    if (!ctx) return undefined

    let rafId = 0
    let pauseStarted = 0
    let hidden = document.hidden
    let random = seededRandom(DEFAULT_SEED)
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const routes = createRoutes()
    let ships = createShips(routes, random, performance.now())

    const draw = (now = performance.now()) => {
      ctx.clearRect(0, 0, IMAGE_WIDTH, IMAGE_HEIGHT)
      drawTrails(ctx, ships, now)
      drawPorts(ctx)
      if (!reducedMotion) drawShips(ctx, ships)
    }

    const update = (now: number) => {
      rafId = 0
      if (hidden || reducedMotion) {
        draw(now)
        return
      }
      ships.forEach((ship) => updateShip(ship, routes, random, now))
      draw(now)
      rafId = requestAnimationFrame(update)
    }

    const startLoop = () => {
      if (!rafId && !hidden && !reducedMotion) {
        rafId = requestAnimationFrame(update)
      } else {
        draw()
      }
    }

    const stopLoop = () => {
      if (rafId) cancelAnimationFrame(rafId)
      rafId = 0
    }

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, DPR_LIMIT)
      const nextFrame = fitFrame()
      Object.assign(frame.style, {
        left: `${nextFrame.x}px`,
        top: `${nextFrame.y}px`,
        width: `${nextFrame.width}px`,
        height: `${nextFrame.height}px`,
      })

      canvas.width = Math.round(nextFrame.width * dpr)
      canvas.height = Math.round(nextFrame.height * dpr)
      canvas.style.width = `${nextFrame.width}px`
      canvas.style.height = `${nextFrame.height}px`
      ctx.setTransform(
        dpr * (nextFrame.width / IMAGE_WIDTH),
        0,
        0,
        dpr * (nextFrame.height / IMAGE_HEIGHT),
        0,
        0,
      )
      draw()
    }

    const onVisibilityChange = () => {
      hidden = document.hidden
      if (hidden) {
        pauseStarted = performance.now()
        stopLoop()
        return
      }

      const pausedFor = performance.now() - pauseStarted
      ships = ships.map((ship) => ({
        ...ship,
        startAt: ship.startAt + pausedFor,
        history: ship.history.map((history) => ({ ...history, time: history.time + pausedFor })),
      }))
      pauseStarted = 0
      startLoop()
    }

    const debouncedResize = debounce(resize, 120)
    random = seededRandom(DEFAULT_SEED)
    ships = createShips(routes, random, performance.now())
    resize()
    startLoop()

    window.addEventListener('resize', debouncedResize)
    document.addEventListener('visibilitychange', onVisibilityChange)

    return () => {
      stopLoop()
      window.removeEventListener('resize', debouncedResize)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [])

  return (
    <div className="shipping-background" aria-hidden="true">
      <div className="shipping-background__frame" ref={frameRef}>
        <img
          className="shipping-background__map"
          ref={imageRef}
          src={worldMapUrl}
          alt=""
          draggable={false}
        />
        <canvas className="shipping-background__canvas" ref={canvasRef} />
      </div>
    </div>
  )
}

function createRoutes(): Route[] {
  return routeConfigs.map((config) => {
    const start = portMap.get(config.start)
    const end = portMap.get(config.end)
    if (!start || !end) throw new Error(`Missing route endpoint for ${config.id}`)

    const endX = config.crossesBoundary && end.x < start.x ? end.x + 1 : end.x
    const pointsNorm = [
      { x: start.x, y: start.y },
      ...config.waypoints,
      { x: endX, y: end.y },
    ]
    const points = pointsNorm.map(pointFromNorm)
    const samples = sampleSpline(points, 280)
    return {
      ...config,
      points,
      samples,
      length: samples[samples.length - 1]?.distance || 1,
    }
  })
}

function createShips(routes: Route[], random: () => number, now: number) {
  return Array.from({ length: 7 }, (_, index) => createShip(index, routes, random, now))
}

function createShip(index: number, routes: Route[], random: () => number, now: number): ShipState {
  return resetShip(
    {
      id: index,
      route: null,
      direction: 1,
      startAt: now,
      duration: 5200,
      opacity: 1,
      history: [],
      position: { x: 0, y: 0 },
      angle: 0,
    },
    routes,
    random,
    now + randomRange(random, 200, 1500),
    index,
  )
}

function resetShip(
  ship: ShipState,
  routes: Route[],
  random: () => number,
  startAt = performance.now() + randomRange(random, 200, 1500),
  index = 0,
) {
  const offset = Math.floor(randomRange(random, 0, routes.length))
  const route = routes[(index + offset) % routes.length]
  ship.route = route
  ship.direction = randomRange(random, 0, 1) > 0.5 ? 1 : -1
  ship.startAt = startAt
  ship.duration = route.duration * randomRange(random, 0.94, 1.08)
  ship.opacity = 0
  ship.history = []
  ship.position = visiblePoint(routePoint(ship, 0))
  ship.angle = 0
  return ship
}

function updateShip(ship: ShipState, routes: Route[], random: () => number, now: number) {
  const elapsed = now - ship.startAt
  if (elapsed < 0) {
    ship.opacity = 0
    return
  }

  const progress = clamp(elapsed / ship.duration, 0, 1)
  const eased = easeInOut(progress)
  const rawPoint = routePoint(ship, eased)
  const tangent = routeTangent(requiredRoute(ship), rawPoint.index)
  const visible = visiblePoint(rawPoint)
  const direction = ship.direction === 1 ? 1 : -1

  ship.position = visible
  ship.angle = Math.atan2(tangent.y * direction, tangent.x * direction)

  const fadeIn = clamp(elapsed / 420, 0, 1)
  const fadeOut = progress >= 1 ? 1 - clamp((elapsed - ship.duration) / ARRIVAL_FADE, 0, 1) : 1
  ship.opacity = Math.min(fadeIn, fadeOut)

  if (progress < 1) pushTrailPoint(ship, visible, now)
  trimTrail(ship, now)

  if (elapsed > ship.duration + ARRIVAL_FADE) {
    resetShip(ship, routes, random, now + randomRange(random, 200, 1500), ship.id)
  }
}

function pointFromNorm(point: Point) {
  return {
    x: point.x * IMAGE_WIDTH,
    y: point.y * IMAGE_HEIGHT,
  }
}

function pointFromPort(name: string) {
  const port = portMap.get(name)
  if (!port) throw new Error(`Missing port ${name}`)
  return pointFromNorm(port)
}

function sampleSpline(points: Point[], targetCount: number): SamplePoint[] {
  const samples: Point[] = []
  for (let index = 0; index < points.length - 1; index += 1) {
    const p0 = points[Math.max(0, index - 1)]
    const p1 = points[index]
    const p2 = points[index + 1]
    const p3 = points[Math.min(points.length - 1, index + 2)]
    const segmentCount = Math.max(18, Math.round(targetCount / (points.length - 1)))

    for (let step = 0; step < segmentCount; step += 1) {
      samples.push(catmullRom(p0, p1, p2, p3, step / segmentCount))
    }
  }
  samples.push(points[points.length - 1])

  let distance = 0
  return samples.map((point, index) => {
    const previous = samples[index - 1]
    if (previous) distance += Math.hypot(point.x - previous.x, point.y - previous.y)
    return { ...point, distance }
  })
}

// Uniform Catmull-Rom keeps hand-placed sea waypoints smooth without changing their intent.
function catmullRom(p0: Point, p1: Point, p2: Point, p3: Point, t: number): Point {
  const t2 = t * t
  const t3 = t2 * t
  return {
    x:
      0.5 *
      (2 * p1.x +
        (-p0.x + p2.x) * t +
        (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 +
        (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3),
    y:
      0.5 *
      (2 * p1.y +
        (-p0.y + p2.y) * t +
        (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 +
        (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3),
  }
}

function sampleRoute(route: Route, progress: number) {
  const target = route.length * clamp(progress, 0, 1)
  const samples = route.samples
  let high = samples.length - 1
  let low = 0

  while (low < high) {
    const mid = Math.floor((low + high) / 2)
    if (samples[mid].distance < target) low = mid + 1
    else high = mid
  }

  const current = samples[low]
  const previous = samples[Math.max(0, low - 1)]
  const span = Math.max(1, current.distance - previous.distance)
  const t = clamp((target - previous.distance) / span, 0, 1)
  return {
    x: lerp(previous.x, current.x, t),
    y: lerp(previous.y, current.y, t),
    index: low,
  }
}

function routePoint(ship: ShipState, progress: number) {
  const route = requiredRoute(ship)
  const routedProgress = ship.direction === 1 ? progress : 1 - progress
  return sampleRoute(route, routedProgress)
}

function routeTangent(route: Route, sampleIndex: number) {
  const samples = route.samples
  const previous = samples[Math.max(0, sampleIndex - 2)]
  const next = samples[Math.min(samples.length - 1, sampleIndex + 2)]
  return { x: next.x - previous.x, y: next.y - previous.y }
}

function visiblePoint(point: Point) {
  let x = point.x
  while (x < 0) x += IMAGE_WIDTH
  while (x > IMAGE_WIDTH) x -= IMAGE_WIDTH
  return { x, y: point.y }
}

function pushTrailPoint(ship: ShipState, point: Point, now: number) {
  const last = ship.history[ship.history.length - 1]
  if (!last || Math.hypot(point.x - last.x, point.y - last.y) > HISTORY_GAP) {
    ship.history.push({ x: point.x, y: point.y, time: now })
  }
}

function trimTrail(ship: ShipState, now: number) {
  const minTime = now - TRAIL_LIFETIME
  while (ship.history.length && ship.history[0].time < minTime) {
    ship.history.shift()
  }
}

function drawPorts(ctx: CanvasRenderingContext2D) {
  for (const port of ports) {
    const { x, y } = pointFromPort(port.name)
    ctx.save()
    ctx.shadowColor = 'rgba(255,255,255,0.82)'
    ctx.shadowBlur = 4
    ctx.fillStyle = 'rgba(255,255,255,0.7)'
    ctx.beginPath()
    ctx.arc(x, y, 1.55, 0, Math.PI * 2)
    ctx.fill()
    ctx.restore()
  }
}

function drawTrails(ctx: CanvasRenderingContext2D, ships: ShipState[], now: number) {
  for (const ship of ships) {
    const history = ship.history
    for (let index = 1; index < history.length; index += 1) {
      if (index % 4 === 0 || index % 4 === 3) continue
      const previous = history[index - 1]
      const current = history[index]
      if (Math.abs(current.x - previous.x) > WRAP_GAP) continue
      const age = now - current.time
      const alpha = clamp(1 - age / TRAIL_LIFETIME, 0, 1) * ship.opacity
      if (alpha <= 0) continue

      ctx.save()
      ctx.globalAlpha = alpha * 0.96
      ctx.strokeStyle = '#ffffff'
      ctx.lineWidth = 3.1
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo(previous.x, previous.y)
      ctx.lineTo(current.x, current.y)
      ctx.stroke()
      ctx.restore()
    }
  }
}

function drawShips(ctx: CanvasRenderingContext2D, ships: ShipState[]) {
  for (const ship of ships) {
    if (ship.opacity <= 0.01) continue
    drawShip(ctx, ship.position.x, ship.position.y, ship.angle, ship.opacity)
  }
}

function drawShip(ctx: CanvasRenderingContext2D, x: number, y: number, angle: number, opacity: number) {
  const size = 12.5
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(angle)
  ctx.scale(size / 12, size / 12)
  ctx.globalAlpha = opacity
  ctx.shadowColor = 'rgba(255,255,255,0.78)'
  ctx.shadowBlur = 9
  ctx.fillStyle = '#ffffff'
  ctx.strokeStyle = 'rgba(24,119,179,0.55)'
  ctx.lineWidth = 1.2
  ctx.beginPath()
  ctx.moveTo(14, 0)
  ctx.quadraticCurveTo(5, -6.3, -9, -4.6)
  ctx.quadraticCurveTo(-13, 0, -9, 4.6)
  ctx.quadraticCurveTo(5, 6.3, 14, 0)
  ctx.fill()
  ctx.stroke()
  ctx.shadowBlur = 0
  ctx.fillStyle = 'rgba(10,103,164,0.32)'
  ctx.fillRect(-3, -2, 6.2, 4)
  ctx.restore()
}

function fitFrame() {
  const viewportWidth = window.innerWidth
  const viewportHeight = window.innerHeight
  const portrait = viewportHeight > viewportWidth * 1.2
  const scale = portrait
    ? Math.min(viewportWidth / IMAGE_WIDTH, viewportHeight / IMAGE_HEIGHT)
    : Math.max(viewportWidth / IMAGE_WIDTH, viewportHeight / IMAGE_HEIGHT)
  const width = IMAGE_WIDTH * scale
  const height = IMAGE_HEIGHT * scale
  const x = (viewportWidth - width) / 2
  const y = portrait ? viewportHeight * 0.5 - height / 2 : (viewportHeight - height) / 2

  return { x, y, width, height }
}

function requiredRoute(ship: ShipState) {
  if (!ship.route) throw new Error(`Ship ${ship.id} has no route`)
  return ship.route
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function lerp(start: number, end: number, t: number) {
  return start + (end - start) * t
}

function randomRange(random: () => number, min: number, max: number) {
  return min + random() * (max - min)
}

function seededRandom(seed: number) {
  let value = seed >>> 0
  return () => {
    value += 0x6d2b79f5
    let result = value
    result = Math.imul(result ^ (result >>> 15), result | 1)
    result ^= result + Math.imul(result ^ (result >>> 7), result | 61)
    return ((result ^ (result >>> 14)) >>> 0) / 4294967296
  }
}

function easeInOut(t: number) {
  return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2
}

function debounce(fn: () => void, wait: number) {
  let timer = 0
  return () => {
    window.clearTimeout(timer)
    timer = window.setTimeout(fn, wait)
  }
}
