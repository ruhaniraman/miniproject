// The in-game 3D scene, ported from design/prototypes/game-3d.html.
// Kept from the prototype: stadium, crowd, goal, procedural players, gait and kick animation, cameras, mini-map.
// Changed: every position comes from the scenario's frames (StatsBomb 120×80), not hand-made keyframes,
// and kits follow the two teams in the moment. three r170: colour spaces and light intensities updated.
import * as THREE from 'three'
import type { Scenario } from '../api'
import type { KitId } from '../data/moments'
import type { CameraMode } from '../session/prefs'
import { isGoal, sampleFrames } from './frames'

type Team = KitId | 'K' | 'K2'
const KIT: Record<Team, { sl: number; shorts: number; socks: number }> = {
  ARG: { sl: 0xc9e1f7, shorts: 0x0d1120, socks: 0xf6f6f6 },
  CRO: { sl: 0xc8102e, shorts: 0xf6f6f6, socks: 0x13308f },
  FRA: { sl: 0x1d2b64, shorts: 0xf6f6f6, socks: 0xc8102e },
  K: { sl: 0xe8a90c, shorts: 0xe8a90c, socks: 0xe8a90c },
  K2: { sl: 0x2fae5a, shorts: 0x2fae5a, socks: 0x2fae5a },
}
const DOT: Record<Team, string> = { ARG: '#6fb0ea', CRO: '#c8102e', FRA: '#3b5fd6', K: '#e8a90c', K2: '#2fae5a' }
const SK = [0xf1c7a5, 0xe0ac82, 0xc68a5e, 0x9c6a43, 0x6e4a2e], HR = [0x1b120c, 0x3a2414, 0x5a3a1e, 0x111111, 0x8a6a3a]
const NUMS = [2, 3, 4, 5, 6, 7, 8, 9, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25]

// StatsBomb (120x80) -> metres (105x68), attacking +X, y down the screen = +Z
const W2 = (x: number, y: number) => new THREE.Vector3((x - 60) * 0.875, 0, (y - 40) * 0.85)
const wrap = (a: number) => ((a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI

interface Human {
  root: THREE.Group; hips: THREE.Group; upper: THREE.Group
  arms: THREE.Group[]; elbows: THREE.Group[]; legs: THREE.Group[]; knees: THREE.Group[]
  ph: number; ph0: number; kt: number; last: THREE.Vector3 | null; sv: number; yaw: number; fresh: boolean
  team: Team; marker?: THREE.Mesh
}

export interface SceneOptions { attack: KitId; defend: KitId; shirt: number; name: string; camera: CameraMode }

export class GameScene {
  private r: THREE.WebGLRenderer
  private s = new THREE.Scene()
  private cam = new THREE.PerspectiveCamera(34, 16 / 9, 1, 600)
  private sun: THREE.DirectionalLight
  private ball: THREE.Mesh
  private net = new THREE.Group()
  private crowd!: THREE.InstancedMesh
  private fans: [number, number, number][] = []
  private fanPh: number[] = []
  private dm = new THREE.Object3D()
  private players = new Map<string, Human>()
  private targetId = 'a1'
  private texCache = new Map<string, THREE.Texture>()
  private cp = new THREE.Vector3(); private cl = new THREE.Vector3(); private camInit = false
  private curNear = 1; private curFov = 34
  private fno = 0
  private goalAt: number | null = null
  private finalT: number
  camera: CameraMode

  constructor(canvas: HTMLCanvasElement, private scenario: Scenario, private opt: SceneOptions, private radar?: CanvasRenderingContext2D | null) {
    this.camera = opt.camera
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
    r.setPixelRatio(Math.min(1.5, window.devicePixelRatio || 1)) // DESIGN.md: cap at 1.5
    r.setSize(canvas.clientWidth || 1280, canvas.clientHeight || 720, false)
    r.toneMapping = THREE.ACESFilmicToneMapping
    // ?shadows=0 on any page turns shadows off for weak laptops; remembered until ?shadows=1.
    const q = new URLSearchParams(location.search).get('shadows')
    if (q) localStorage.setItem('dribbl.shadows', q)
    r.shadowMap.enabled = (q ?? localStorage.getItem('dribbl.shadows')) !== '0'
    r.shadowMap.type = THREE.PCFSoftShadowMap
    const s = this.s
    s.background = new THREE.Color(0x0c1018)
    s.fog = new THREE.Fog(0x0c1018, 170, 360)
    s.add(new THREE.HemisphereLight(0xdfe9ff, 0x1f3a14, 0.62 * Math.PI))
    const sun = this.sun = new THREE.DirectionalLight(0xfff1dc, 1.8 * Math.PI)
    sun.castShadow = true; s.add(sun); s.add(sun.target)
    const sc = sun.shadow.camera; sc.left = -22; sc.right = 22; sc.top = 22; sc.bottom = -22; sc.near = 1; sc.far = 150
    sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03
    this.buildStadium()
    this.ball = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 12), new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.5 }))
    this.ball.castShadow = true; s.add(this.ball)
    this.buildPlayers()
    const shots = scenario.pro_actions.filter(a => a.action === 'ground_shot' || a.action === 'volley')
    this.finalT = (shots.length ? shots[shots.length - 1] : scenario.pro_actions[scenario.pro_actions.length - 1])?.t ?? 0
  }

  private lam = (c: number) => new THREE.MeshLambertMaterial({ color: c })

  private buildStadium() {
    const s = this.s
    const gc = document.createElement('canvas'); gc.width = 2048; gc.height = 512; const g = gc.getContext('2d')!
    const NS = 18, sw = 2048 / NS
    for (let i = 0; i < NS; i++) { g.fillStyle = i % 2 ? '#2a7323' : '#35862b'; g.fillRect(i * sw, 0, sw + 1, 512) }
    for (let i = 0; i < 26000; i++) { g.fillStyle = Math.random() < 0.6 ? `rgba(0,30,0,${Math.random() * 0.09})` : `rgba(160,230,110,${Math.random() * 0.04})`; g.fillRect(Math.random() * 2048, Math.random() * 512, 2, 3) }
    const gt = new THREE.CanvasTexture(gc); gt.colorSpace = THREE.SRGBColorSpace; gt.anisotropy = 8
    const pitch = new THREE.Mesh(new THREE.PlaneGeometry(120, 80), new THREE.MeshLambertMaterial({ map: gt }))
    pitch.rotation.x = -Math.PI / 2; pitch.receiveShadow = true; s.add(pitch)
    const outer = new THREE.Mesh(new THREE.PlaneGeometry(160, 110), this.lam(0x23611c))
    outer.rotation.x = -Math.PI / 2; outer.position.y = -0.05; outer.receiveShadow = true; s.add(outer)
    const lm = new THREE.MeshBasicMaterial({ color: 0xf4f4f4, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 })
    const ln = (x1: number, z1: number, x2: number, z2: number) => {
      const dx = x2 - x1, dz = z2 - z1, L = Math.hypot(dx, dz)
      const m = new THREE.Mesh(new THREE.PlaneGeometry(L, 0.13), lm)
      m.rotation.x = -Math.PI / 2; m.rotation.z = -Math.atan2(dz, dx); m.position.set((x1 + x2) / 2, 0.03, (z1 + z2) / 2); s.add(m)
    }
    const rc = (x1: number, z1: number, x2: number, z2: number) => { ln(x1, z1, x2, z1); ln(x2, z1, x2, z2); ln(x2, z2, x1, z2); ln(x1, z2, x1, z1) }
    rc(-52.5, -34, 52.5, 34); ln(0, -34, 0, 34)
    ;[1, -1].forEach(sg => { rc(sg * 36, -20.16, sg * 52.5, 20.16); rc(sg * 47, -9.16, sg * 52.5, 9.16) })
    const cc = new THREE.Mesh(new THREE.RingGeometry(9.1, 9.23, 64), lm); cc.rotation.x = -Math.PI / 2; cc.position.y = 0.03; s.add(cc)
    const wm = new THREE.MeshLambertMaterial({ color: 0xffffff })
    const post = (x: number, z: number) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 2.44, 10), wm); m.position.set(x, 1.22, z); m.castShadow = true; s.add(m) }
    post(52.5, -3.66); post(52.5, 3.66)
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 7.32, 10), wm); bar.rotation.x = Math.PI / 2; bar.position.set(52.5, 2.44, 0); s.add(bar)
    const nv: number[] = []
    for (let i = 0; i <= 36; i++) { const z = -3.66 + i * 7.32 / 36; nv.push(54.5, 0, z, 54.5, 2.44, z, 52.5, 2.44, z, 54.5, 2.44, z) }
    for (let j = 0; j <= 12; j++) { const y = j * 2.44 / 12; nv.push(54.5, y, -3.66, 54.5, y, 3.66, 52.5, y, -3.66, 54.5, y, -3.66, 52.5, y, 3.66, 54.5, y, 3.66) }
    for (let i = 0; i <= 10; i++) { const x = 52.5 + i * 2 / 10; nv.push(x, 2.44, -3.66, x, 2.44, 3.66, x, 0, -3.66, x, 2.44, -3.66, x, 0, 3.66, x, 2.44, 3.66) }
    const ng = new THREE.BufferGeometry(); ng.setAttribute('position', new THREE.Float32BufferAttribute(nv, 3))
    this.net.add(new THREE.LineSegments(ng, new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7 }))); s.add(this.net)
    const TI = 12, RISE = 0.95, DEP = 1.05, standM = this.lam(0x262a34)
    for (let i = 0; i < TI; i++) {
      const h = (i + 1) * RISE
      ;[1, -1].forEach(sg => {
        const b = new THREE.Mesh(new THREE.BoxGeometry(140, h, DEP), standM); b.position.set(0, h / 2, sg * (40 + i * DEP)); s.add(b)
        const e = new THREE.Mesh(new THREE.BoxGeometry(DEP, h, 96), standM); e.position.set(sg * (60 + i * DEP), h / 2, 0); s.add(e)
      })
    }
    const roofM = this.lam(0x171a21)
    // Roof on the far side only: the broadcast camera sits above the near stand and would look through a near roof.
    { const rf = new THREE.Mesh(new THREE.BoxGeometry(150, 0.6, 16), roofM); rf.position.set(0, TI * RISE + 6, -(40 + TI * DEP - 4)); s.add(rf) }
    const pal = [0x4f8fd0, 0xf0f0f0, 0x4f8fd0, 0x1a2a55, 0xb81d24, 0xe5b815, 0x232323, 0x5c6a80, 0xc08b66, 0x4f8fd0, 0xf0f0f0, 0x2d4f8a]
    for (let i = 0; i < TI; i++) {
      const y = (i + 1) * RISE + 0.33
      for (let x = -68; x <= 68; x += 0.62) { if (Math.random() < 0.06) continue; this.fans.push([x, y, 40 + i * DEP]); this.fans.push([x, y, -(40 + i * DEP)]) }
      for (let z = -46; z <= 46; z += 0.62) { if (Math.random() < 0.06) continue; this.fans.push([60 + i * DEP, y, z]); this.fans.push([-(60 + i * DEP), y, z]) }
    }
    // DESIGN.md: instanced crowd, updated every other frame
    this.crowd = new THREE.InstancedMesh(new THREE.BoxGeometry(0.4, 0.66, 0.3), new THREE.MeshLambertMaterial(), this.fans.length)
    const col = new THREE.Color()
    this.fanPh = this.fans.map(() => Math.random() * 6.28)
    this.fans.forEach((f, i) => {
      this.dm.position.set(f[0], f[1], f[2]); this.dm.updateMatrix(); this.crowd.setMatrixAt(i, this.dm.matrix)
      col.setHex(pal[(Math.random() * pal.length) | 0]); col.multiplyScalar(0.75 + Math.random() * 0.3); this.crowd.setColorAt(i, col)
    })
    s.add(this.crowd)
    // Advertising boards: our own text, no sponsor logos (DESIGN.md section 7)
    const k = document.createElement('canvas'); k.width = 1024; k.height = 64; const x = k.getContext('2d')!
    const gr = x.createLinearGradient(0, 0, 0, 64); gr.addColorStop(0, '#1d44e0'); gr.addColorStop(1, '#0a1f8f'); x.fillStyle = gr; x.fillRect(0, 0, 1024, 64)
    x.fillStyle = '#ffffff'; x.font = '500 34px sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'
    for (let i = 0; i < 4; i++) x.fillText(i % 2 ? 'dribbl · UDAYA 2.0' : '⟷', 128 + i * 256, 34)
    const bt = new THREE.CanvasTexture(k); bt.colorSpace = THREE.SRGBColorSpace
    const bM = new THREE.MeshBasicMaterial({ map: bt })
    for (let i = 0; i < 7; i++) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(15, 1), bM); m.position.set(-45 + i * 15, 0.5, -37.5); s.add(m)
      const m2 = m.clone(); m2.position.z = 37.5; m2.rotation.y = Math.PI; s.add(m2)
    }
    ;[1, -1].forEach(sg => { for (let i = 0; i < 4; i++) { const m = new THREE.Mesh(new THREE.PlaneGeometry(15, 1), bM); m.position.set(sg * 57, 0.5, -22.5 + i * 15); m.rotation.y = -sg * Math.PI / 2; s.add(m) } })
    ;[[70, 54], [-70, 54], [70, -54], [-70, -54]].forEach(p => {
      const t = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.8, 42, 8), this.lam(0x3a3f4a)); t.position.set(p[0], 21, p[1]); s.add(t)
      const h = new THREE.Mesh(new THREE.BoxGeometry(7, 3.5, 1), new THREE.MeshBasicMaterial({ color: 0xfffaf0 })); h.position.set(p[0] * 0.97, 43, p[1] * 0.97); h.lookAt(0, 0, 0); s.add(h)
    })
  }

  private shirtTex(team: Team, num: number, name: string) {
    const key = team + num + name
    const hit = this.texCache.get(key); if (hit) return hit
    const k = document.createElement('canvas'); k.width = 512; k.height = 256; const x = k.getContext('2d')!
    if (team === 'ARG') { x.fillStyle = '#f6f6f6'; x.fillRect(0, 0, 512, 256); x.fillStyle = '#4d98dc'; for (let i = 0; i < 10; i += 2) x.fillRect(i * 51.2 + 12, 0, 30, 256) }
    else if (team === 'CRO') { for (let i = 0; i < 16; i++) for (let j = 0; j < 8; j++) { x.fillStyle = (i + j) % 2 ? '#f6f6f6' : '#c8102e'; x.fillRect(i * 32, j * 32, 32, 32) } x.fillStyle = 'rgba(246,246,246,0.92)'; x.fillRect(186, 36, 140, 190) }
    else if (team === 'FRA') { x.fillStyle = '#1d2b64'; x.fillRect(0, 0, 512, 256) }
    else { x.fillStyle = team === 'K' ? '#e8a90c' : '#2fae5a'; x.fillRect(0, 0, 512, 256) }
    x.textAlign = 'center'; x.textBaseline = 'middle'
    x.fillStyle = team === 'CRO' ? '#13245e' : team === 'FRA' ? '#ffffff' : team === 'ARG' ? '#0b1733' : '#1a1a00'
    if (name) { x.font = 'bold 30px sans-serif'; x.fillText(name, 256, 64) }
    x.font = 'bold 112px sans-serif'; x.fillText(String(num), 256, 152)
    const t = new THREE.CanvasTexture(k); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4
    this.texCache.set(key, t); return t
  }

  private human(team: Team, num: number, name: string, marker = false): Human {
    const kit = KIT[team]
    const Mt = (c: number, map?: THREE.Texture) => new THREE.MeshStandardMaterial({ color: map ? 0xffffff : c, map: map ?? null, roughness: 0.65 })
    const cyl = (a: number, b: number, h: number) => new THREE.CylinderGeometry(a, b, h, 14)
    const skin = Mt(SK[(Math.random() * SK.length) | 0]), hair = Mt(HR[(Math.random() * HR.length) | 0]), shirt = Mt(0, this.shirtTex(team, num, name))
    const sleeve = Mt(kit.sl), shorts = Mt(kit.shorts), socks = Mt(kit.socks), boots = Mt(0x121212)
    const root = new THREE.Group()
    const add = (p: THREE.Object3D, geo: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = true; p.add(o); return o }
    const hips = new THREE.Group(); hips.position.y = 0.95; root.add(hips)
    const upper = new THREE.Group(); hips.add(upper)
    add(hips, cyl(0.18, 0.2, 0.22), shorts, 0, -0.03, 0); add(upper, cyl(0.21, 0.17, 0.58), shirt, 0, 0.33, 0)
    add(upper, new THREE.SphereGeometry(0.21, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), sleeve, 0, 0.62, 0).scale.y = 0.45
    add(upper, cyl(0.055, 0.065, 0.12), skin, 0, 0.72, 0)
    const head = new THREE.Group(); head.position.y = 0.87; upper.add(head)
    add(head, new THREE.SphereGeometry(0.115, 18, 14), skin, 0, 0, 0).scale.set(0.95, 1.12, 1.02)
    const hr = add(head, new THREE.SphereGeometry(0.124, 18, 10, 0, Math.PI * 2, 0, Math.PI * 0.52), hair, 0, 0.025, -0.012); hr.rotation.x = -0.25
    add(head, new THREE.SphereGeometry(0.03, 8, 6), skin, 0, -0.01, 0.11)
    const arms: THREE.Group[] = [], elbows: THREE.Group[] = [], legs: THREE.Group[] = [], knees: THREE.Group[] = []
    ;[1, -1].forEach(sd => {
      const a = new THREE.Group(); a.position.set(sd * 0.255, 0.56, 0); a.rotation.z = sd * 0.09; upper.add(a)
      add(a, cyl(0.075, 0.068, 0.17), sleeve, 0, -0.06, 0); add(a, cyl(0.052, 0.046, 0.28), skin, 0, -0.16, 0)
      const e = new THREE.Group(); e.position.y = -0.3; a.add(e); add(e, cyl(0.046, 0.036, 0.26), skin, 0, -0.13, 0); add(e, new THREE.SphereGeometry(0.045, 10, 8), skin, 0, -0.28, 0)
      arms.push(a); elbows.push(e)
      const l = new THREE.Group(); l.position.set(sd * 0.1, 0, 0); hips.add(l)
      add(l, cyl(0.105, 0.095, 0.22), shorts, 0, -0.1, 0); add(l, cyl(0.085, 0.068, 0.24), skin, 0, -0.31, 0)
      const kn = new THREE.Group(); kn.position.y = -0.45; l.add(kn)
      add(kn, cyl(0.068, 0.048, 0.42), socks, 0, -0.2, 0); add(kn, new THREE.BoxGeometry(0.1, 0.075, 0.25), boots, 0, -0.44, 0.05)
      legs.push(l); knees.push(kn)
    })
    const h: Human = { root, hips, upper, arms, elbows, legs, knees, ph: Math.random() * 6, ph0: Math.random() * 6, kt: 0, last: null, sv: 0, yaw: 0, fresh: true, team }
    if (marker) {
      const mk = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.4, 3), new THREE.MeshBasicMaterial({ color: 0xb8f01e }))
      mk.rotation.x = Math.PI; mk.position.y = 2.3; root.add(mk); h.marker = mk
    }
    this.s.add(root)
    return h
  }

  private buildPlayers() {
    const f0 = this.scenario.frames[0]
    const target = f0.players.find(p => p.is_target)
    if (target) this.targetId = target.id
    const defenders = f0.players.filter(p => p.team === 'defend')
    const attackers = f0.players.filter(p => p.team === 'attack')
    const defKeeper = defenders.reduce((a, b) => (b.x > a.x ? b : a), defenders[0])
    const attKeeper = attackers.reduce((a, b) => (b.x < a.x ? b : a), attackers[0])
    let n = 0
    for (const p of f0.players) {
      let team: Team = p.team === 'attack' ? this.opt.attack : this.opt.defend
      if (p === defKeeper && p.x > 100) team = 'K'
      if (p === attKeeper && p.x < 20) team = 'K2'
      const isT = p.id === this.targetId
      const num = isT ? this.opt.shirt : team === 'K' || team === 'K2' ? 1 : NUMS[n++ % NUMS.length]
      this.players.set(p.id, this.human(team, num, isT ? this.opt.name : '', isT))
    }
  }

  private turnTo(h: Human, ty: number, dt: number) {
    if (h.fresh) { h.yaw = ty; h.fresh = false } else h.yaw += wrap(ty - h.yaw) * Math.min(1, dt * 9)
    h.root.rotation.y = h.yaw
  }

  private gait(h: Human, sp: number, dt: number) {
    h.sv += (sp - h.sv) * Math.min(1, dt * 6)
    const v = h.sv, a = Math.min(1, v / 7)
    if (dt > 0) h.ph += dt * (v > 0.3 ? 3.5 + v * 0.85 : 0)
    const S = Math.sin(h.ph), C = Math.cos(h.ph), t = performance.now() * 0.002
    h.legs[0].rotation.x = -S * 0.85 * a; h.legs[1].rotation.x = S * 0.85 * a
    h.knees[0].rotation.x = 0.06 + Math.max(0, C) * 1.3 * a; h.knees[1].rotation.x = 0.06 + Math.max(0, -C) * 1.3 * a
    h.arms[0].rotation.x = S * 0.75 * a; h.arms[1].rotation.x = -S * 0.75 * a
    h.elbows.forEach(e => (e.rotation.x = -(0.3 + 1.1 * a)))
    h.upper.rotation.x = 0.05 + 0.16 * a + (a < 0.1 ? Math.sin(t + h.ph0) * 0.02 : 0)
    h.hips.position.y = 0.95 - 0.04 * a + Math.abs(S) * 0.06 * a
    if (h.kt > 0) {
      h.kt -= dt
      const u = Math.min(1, 1 - h.kt / 0.4)
      let an: number, kn: number
      if (u < 0.4) { an = 0.8 * (u / 0.4); kn = 1.3 * (u / 0.4) } else { const w = (u - 0.4) / 0.6; an = 0.8 - 2.2 * w; kn = 1.3 * (1 - w) }
      h.legs[1].rotation.x = an; h.knees[1].rotation.x = kn; h.arms[0].rotation.x = -0.7; h.arms[1].rotation.x = 0.5; h.upper.rotation.x = -0.12
    }
  }

  /** Play the kick animation on the player's figure (the right leg, like the sensor). */
  kick(strength = 1) { const h = this.players.get(this.targetId); if (h) h.kt = 0.4 * Math.max(0.5, strength) }

  get goalScored() { return this.goalAt !== null }

  resize(w: number, h: number) { this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix() }

  private lens(near: number, fov: number) {
    if (near !== this.curNear || Math.abs(fov - this.curFov) > 0.01) { this.cam.near = near; this.cam.fov = fov; this.curNear = near; this.curFov = fov; this.cam.updateProjectionMatrix() }
  }

  /** Draws one frame at scenario time t (seconds since the attempt started; negative = before kick-off). Returns the camera label. */
  render(t: number, dt: number, now: number): string {
    this.fno++
    const frames = this.scenario.frames
    const tt = Math.max(0, t)
    const snap = sampleFrames(frames, tt)
    const goal = W2(120, 40)
    // Ball height: the frames are 2D, so lift the ball into the air before a volley.
    let by = 0.11
    for (const a of this.scenario.pro_actions) {
      if (a.action === 'volley' && tt > a.t - 1.1 && tt <= a.t) { const u = (tt - (a.t - 1.1)) / 1.1; by = 0.11 + 1.9 * Math.sin(Math.PI * 0.88 * u) }
      if ((a.action === 'volley' || a.action === 'ground_shot') && tt > a.t && tt < a.t + 1.2 && snap.ball.x > 110) by = Math.max(by, 0.11 + 0.6 * Math.sin(Math.PI * (tt - a.t) / 1.2))
    }
    const bp = W2(snap.ball.x, snap.ball.y); bp.y = by
    if (snap.ball.x > 120) { bp.x = Math.min(bp.x, 54.2); bp.y = Math.max(by, 0.4) }
    this.ball.position.copy(bp)
    if (this.goalAt === null && isGoal(snap.ball)) this.goalAt = t
    const sinceGoal = this.goalAt === null ? -1 : t - this.goalAt
    this.net.scale.x = sinceGoal >= 0 ? 1 + 0.06 * Math.max(0, 1 - sinceGoal * 2.5) : 1

    for (const [id, h] of this.players) {
      const p = snap.players.get(id); if (!p) continue
      const v = W2(p.x, p.y)
      let sp = 0, ty = h.yaw
      if (h.last && dt > 0) {
        sp = v.distanceTo(h.last) / dt
        const dx = v.x - h.last.x, dz = v.z - h.last.z
        if (Math.hypot(dx, dz) > 2e-3 && sp > 0.6) ty = Math.atan2(dx, dz)
        else ty = Math.atan2(bp.x - v.x, bp.z - v.z)
      } else ty = Math.atan2(bp.x - v.x, bp.z - v.z)
      if (dt > 0 || !h.last) h.last = v.clone()
      h.root.position.copy(v)
      // Keeper dives once the ball goes in
      if (h.team === 'K' && sinceGoal >= 0) { const d = Math.min(1, sinceGoal / 0.35); h.root.rotation.z = 1.1 * d; h.root.position.y = 0.3 * d }
      this.turnTo(h, ty, dt)
      this.gait(h, Math.min(sp, 9), dt)
    }
    const you = this.players.get(this.targetId)!
    if (you.marker) you.marker.position.y = 2.3 + Math.sin(now * 0.006) * 0.07

    const focus = t < 0 ? you.root.position : bp
    this.sun.position.set(focus.x + 20, 60, focus.z + 30); this.sun.target.position.set(focus.x, 0, focus.z)

    // Crowd: every other frame; jumps after the goal
    const cheer = sinceGoal >= 0 && sinceGoal < 6
    if (this.fno % 2 === 0 || cheer) {
      const amp = cheer ? 0.35 : 0.05
      for (let i = 0; i < this.fans.length; i++) {
        const f = this.fans[i]
        this.dm.position.set(f[0], f[1] + Math.max(0, Math.sin(now * 0.006 * (cheer ? 2.2 : 1) + this.fanPh[i])) * amp, f[2])
        this.dm.updateMatrix(); this.crowd.setMatrixAt(i, this.dm.matrix)
      }
      this.crowd.instanceMatrix.needsUpdate = true
    }

    // Cameras: 1 broadcast, 2 chase, 3 POV; intro orbit before kick-off; behind the goal after a goal.
    const tp = new THREE.Vector3(), tl = new THREE.Vector3()
    let mode: string, snapCam = false, k = 0.05, near = 1, fov = 34, hideYou = false
    const yv = you.root.position
    const bx = Math.max(-30, Math.min(38, bp.x))
    if (t < 0) {
      const a = 0.9 + now * 0.00045
      tp.set(yv.x + Math.sin(a) * 3.4, 1.55, yv.z + Math.cos(a) * 3.4); tl.set(yv.x, 1.3, yv.z); mode = 'PLAYER INTRO'; snapCam = true
    } else if (sinceGoal >= 0.4 && sinceGoal < 2.6) {
      tp.set(58.5, 2.3, bp.z * 0.3 - 3.5); tl.set(44, 1, bp.z * 0.5 + 2); mode = 'BEHIND THE GOAL'; snapCam = true; fov = 40
    } else if (this.camera === 'broadcast') {
      const close = Math.abs(tt - this.finalT) < 1.6
      tp.set(bx - (close ? 2 : 4), close ? 17 : 24, close ? 50 : 60)
      tl.set(bx + (close ? 3 : 2), 0, bp.z * (close ? 0.5 : 0.45) + (close ? 5 : 6))
      mode = close ? 'BROADCAST · CLOSE' : 'BROADCAST'
    } else if (this.camera === 'chase') {
      const f = sinceGoal >= 0 ? bp : yv
      const dir = goal.clone().sub(f); dir.y = 0; dir.normalize()
      tp.copy(f).addScaledVector(dir, -8.5); tp.y = 3.6; tl.copy(f).addScaledVector(dir, 7); tl.y = 0.9
      mode = 'CHASE'; fov = 50; near = 0.5; k = 0.08
    } else {
      const fw = new THREE.Vector3(Math.sin(you.yaw), 0, Math.cos(you.yaw))
      const bob = Math.abs(Math.sin(you.ph)) * 0.04 * Math.min(1, you.sv / 7)
      tp.copy(yv).addScaledVector(fw, 0.12); tp.y = 1.74 + bob; tl.copy(tp).addScaledVector(fw, 10); tl.y = 0.35
      mode = 'PLAYER POV'; fov = 72; near = 0.08; snapCam = true; hideYou = true
    }
    you.root.visible = !hideYou
    this.lens(near, fov)
    if (!this.camInit || snapCam) { this.cp.copy(tp); this.cl.copy(tl); this.camInit = true } else { this.cp.lerp(tp, k); this.cl.lerp(tl, 0.1) }
    this.cam.position.copy(this.cp); this.cam.lookAt(this.cl)
    this.drawRadar(bp)
    this.r.render(this.s, this.cam)
    return mode
  }

  setCamera(c: CameraMode) { this.camera = c; this.camInit = false }

  private drawRadar(bp: THREE.Vector3) {
    const rd = this.radar; if (!rd) return
    const w = 168, h = 108
    rd.clearRect(0, 0, w, h); rd.fillStyle = 'rgba(18,52,22,0.8)'; rd.fillRect(0, 0, w, h)
    rd.strokeStyle = 'rgba(255,255,255,0.7)'; rd.lineWidth = 1; rd.strokeRect(4.5, 4.5, w - 9, h - 9)
    rd.beginPath(); rd.moveTo(w / 2, 4.5); rd.lineTo(w / 2, h - 4.5); rd.stroke()
    rd.beginPath(); rd.arc(w / 2, h / 2, 12, 0, 6.29); rd.stroke()
    const mx = (x: number) => 4.5 + (x + 52.5) / 105 * (w - 9), mz = (z: number) => 4.5 + (z + 34) / 68 * (h - 9)
    rd.strokeRect(mx(36), mz(-20.16), mx(52.5) - mx(36), mz(20.16) - mz(-20.16))
    rd.strokeRect(mx(-52.5), mz(-20.16), mx(-36) - mx(-52.5), mz(20.16) - mz(-20.16))
    for (const [id, p] of this.players) {
      if (id === this.targetId) continue
      rd.fillStyle = DOT[p.team]; rd.beginPath(); rd.arc(mx(p.root.position.x), mz(p.root.position.z), 2.6, 0, 6.29); rd.fill()
    }
    const you = this.players.get(this.targetId)!
    rd.fillStyle = '#C8F65A'; rd.beginPath(); rd.arc(mx(you.root.position.x), mz(you.root.position.z), 3.6, 0, 6.29); rd.fill()
    rd.fillStyle = '#fff'; rd.beginPath(); rd.arc(mx(bp.x), mz(bp.z), 1.8, 0, 6.29); rd.fill()
  }

  dispose() {
    this.s.traverse(o => {
      const m = o as THREE.Mesh
      m.geometry?.dispose()
      const mat = m.material as THREE.Material | THREE.Material[] | undefined
      ;(Array.isArray(mat) ? mat : mat ? [mat] : []).forEach(x => x.dispose())
    })
    this.texCache.forEach(t => t.dispose())
    this.r.dispose()
  }
}
