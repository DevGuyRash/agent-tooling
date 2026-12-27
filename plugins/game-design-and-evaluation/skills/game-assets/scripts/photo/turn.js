// The model itself in the page: where its picture was, turned by whoever looks at it. Reads a .glb and draws it the way a game does, with nothing but what every browser has.
// It takes the place of the picture exactly, because it looks from the same spot through the same frame, by the light that the picture was taken in.
(() => {
  "use strict";
  const trial = document.createElement("canvas").getContext("webgl2");
  if (!trial) return; // the pictures stay as they are
  trial.getExtension("WEBGL_lose_context")?.loseContext();

  const UNDER = 0.15; // how much darker it is right under what stands there than the lamps by themselves make it
  const STAY = 1.1, BACK = 0.6, SWITCH = 0.25; // seconds that a movement which doesn't end as it began stays at its end, takes to go back, and that any two take to run into each other

  // --- small sums ---------------------------------------------------------------------------------------------------------------------------
  const one = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const mul = (a, b) => {
    const o = new Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    return o;
  };
  const placed = (t, q, s) => {
    const [x, y, z, w] = q, [a, b, c] = s;
    return [(1 - 2 * (y * y + z * z)) * a, 2 * (x * y + z * w) * a, 2 * (x * z - y * w) * a, 0, 2 * (x * y - z * w) * b, (1 - 2 * (x * x + z * z)) * b, 2 * (y * z + x * w) * b, 0,
      2 * (x * z + y * w) * c, 2 * (y * z - x * w) * c, (1 - 2 * (x * x + y * y)) * c, 0, t[0], t[1], t[2], 1];
  };
  const mirrored = (m) => m[0] * (m[5] * m[10] - m[9] * m[6]) - m[4] * (m[1] * m[10] - m[9] * m[2]) + m[8] * (m[1] * m[6] - m[5] * m[2]) < 0;
  const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const smooth = (k) => k * k * (3 - 2 * k);
  const between = (a, b, k, turns) => { // turns: they say how far something is turned, which goes the short way round
    if (!turns) return a.map((v, i) => v + (b[i] - v) * k);
    let d = a.reduce((sum, v, i) => sum + v * b[i], 0), p = 1 - k, r = k;
    if (Math.abs(d) < 0.9995) { const t = Math.acos(Math.abs(d)), n = Math.sin(t); p = Math.sin((1 - k) * t) / n; r = Math.sin(k * t) / n; }
    const o = a.map((v, i) => p * v + (d < 0 ? -r : r) * b[i]), l = Math.hypot(...o);
    return o.map((v) => v / l);
  };
  const mixed = (a, b, k) => a.map((node, i) => node.map((v, path) => (v === b[i][path] ? v : between(v, b[i][path], k, path === 1))));
  const upright = [1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1]; // a .glb has y up, and these pages z

  // --- the file -----------------------------------------------------------------------------------------------------------------------------
  const KINDS = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
  const GET = { 5120: "getInt8", 5121: "getUint8", 5122: "getInt16", 5123: "getUint16", 5125: "getUint32", 5126: "getFloat32" };
  const WIDE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
  const MOST = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };

  async function opened(bytes) {
    const from = new DataView(bytes), long = from.getUint32(12, true), rest = 20 + long + 8;
    const file = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, long)));
    const rows = (which, off, type, many, wide) => {
      const b = file.bufferViews[which], Kind = KINDS[type], size = Kind.BYTES_PER_ELEMENT, start = rest + (b.byteOffset || 0) + (off || 0), step = b.byteStride || wide * size;
      if (step === wide * size && start % size === 0) return new Kind(bytes, start, many * wide);
      const out = new Kind(many * wide);
      for (let k = 0; k < many; k++) for (let c = 0; c < wide; c++) out[k * wide + c] = from[GET[type]](start + k * step + c * size, true);
      return out;
    };
    const numbers = (i, plain) => { // plain: whole numbers as they are, such as which corners make a triangle
      const a = file.accessors[i], wide = WIDE[a.type], type = a.componentType, by = a.normalized ? MOST[type] : 1;
      let out = a.bufferView === undefined ? new KINDS[type](a.count * wide) : rows(a.bufferView, a.byteOffset, type, a.count, wide);
      if (a.sparse) { // only what differs is written down
        const { count, indices, values } = a.sparse, at = rows(indices.bufferView, indices.byteOffset, indices.componentType, count, 1), now = rows(values.bufferView, values.byteOffset, type, count, wide);
        out = out.slice();
        at.forEach((k, j) => out.set(now.subarray(j * wide, (j + 1) * wide), k * wide));
      }
      return plain || type === 5126 ? out : Float32Array.from(out, (v) => Math.max(v / by, -1));
    };
    const pictures = await Promise.all((file.images || []).map((image) => {
      const b = file.bufferViews[image.bufferView];
      return createImageBitmap(new Blob([new Uint8Array(bytes, rest + (b.byteOffset || 0), b.byteLength)], { type: image.mimeType }), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
    }));
    return { file, numbers, pictures };
  }

  // --- how it's drawn -----------------------------------------------------------------------------------------------------------------------
  const CORNERS = `#version 300 es
  precision highp float; precision highp sampler2D;
  layout(location=0) in vec3 at; layout(location=1) in vec3 facing; layout(location=2) in vec2 uv; layout(location=3) in vec4 tint; layout(location=4) in vec4 bones; layout(location=5) in vec4 share; layout(location=6) in vec2 uv2;
  uniform mat4 place, look; uniform sampler2D joints; uniform int bent;
  out vec3 spot, out_; out vec4 map; out vec4 hue;
  mat4 bone(float i) { int k = int(i); return mat4(texelFetch(joints, ivec2(0, k), 0), texelFetch(joints, ivec2(1, k), 0), texelFetch(joints, ivec2(2, k), 0), texelFetch(joints, ivec2(3, k), 0)); }
  void main() {
    mat4 m = place;
    if (bent == 1) m = bone(bones.x) * share.x + bone(bones.y) * share.y + bone(bones.z) * share.z + bone(bones.w) * share.w;
    vec4 p = m * vec4(at, 1.0);
    spot = p.xyz; out_ = mat3(m) * facing; map = vec4(uv, uv2); hue = tint;
    gl_Position = look * p;
  }`;
  // The lamps and what comes from everywhere turn with the camera, so that every side is lit alike. All of that comes with the page.
  const DOTS = `#version 300 es
  precision highp float; precision highp sampler2D; precision highp sampler2DShadow;
  in vec3 spot, out_; in vec4 map; in vec4 hue; out vec4 dot_;
  uniform vec4 base, parts; uniform vec3 glow, gleam, eye, middle; uniform float cut, coat, reach, plain, glass; uniform int solid, worn[5], sets[5]; uniform mat3 maps[5], turn;
  uniform sampler2D paint, shine, bumps, glows, dims; uniform vec4 lampAt[4], lampHue[4], dome[4]; uniform vec3 soft[2]; uniform mat4 shadowOf[2]; uniform sampler2DShadow shadow, second;
  vec2 mapped(int i) { return (maps[i] * vec3(sets[i] == 1 ? map.zw : map.xy, 1.)).xy; }
  vec3 around(vec3 d, float r) {
    vec3 c = dome[0].yzw;
    for (int i = 1; i < 4; i++) c = mix(c, dome[i].yzw, clamp((d.z - dome[i - 1].x) / max(dome[i].x - dome[i - 1].x, 1e-4), 0., 1.));
    return mix(c, soft[0] + d.z * soft[1], r);
  }
  float ggx(float nh, float a) { float a2 = a * a, d = nh * nh * (a2 - 1.) + 1.; return a2 / (3.14159 * d * d + 1e-7); }
  float seenBy(float nl, float nv, float a) { float k = a * .5; return .25 / ((nl * (1. - k) + k) * (nv * (1. - k) + k) + 1e-5); }
  vec3 toned(vec3 c) { // Khronos' PBR Neutral, https://github.com/KhronosGroup/ToneMapping
    float x = min(c.r, min(c.g, c.b)), off = x < .08 ? x - 6.25 * x * x : .04; c -= off;
    float peak = max(c.r, max(c.g, c.b)); if (peak < .76) return c;
    float d = .24, new_ = 1. - d * d / (peak + d - .76); c *= new_ / peak;
    return mix(c, vec3(new_), 1. - 1. / (.15 * (peak - new_) + 1.));
  }
  void main() {
    if (coat == 2.) { dot_ = vec4(.012, .016, .03, 1.) * .8; return; }
    vec4 own = base * hue; if (worn[0] == 1) { vec4 t = texture(paint, mapped(0)); own *= vec4(pow(t.rgb, vec3(2.2)), t.a); }
    if (own.a < cut) discard;
    float metal = parts.x, rough = parts.y, shade = 1., clear = glass;
    if (worn[1] == 1) { vec3 t = texture(shine, mapped(1)).rgb; metal *= t.b; rough *= t.g; }
    if (worn[4] == 1) shade = mix(1., texture(dims, mapped(4)).r, parts.w);
    vec3 light = glow, f0 = gleam; if (worn[3] == 1) light *= pow(texture(glows, mapped(3)).rgb, vec3(2.2));
    vec3 n = normalize(out_), v = normalize(eye - spot);
    if (!gl_FrontFacing) n = -n;
    if (worn[2] == 1) {
      vec3 a = dFdx(spot), b = dFdy(spot); vec2 m0 = mapped(2), s = dFdx(m0), t = dFdy(m0); vec3 p = cross(b, n), q = cross(n, a), x = p * s.x + q * t.x, y = p * s.y + q * t.y;
      float m = inversesqrt(max(max(dot(x, x), dot(y, y)), 1e-20)); vec3 r = texture(bumps, m0).xyz * 2. - 1.; r.xy *= parts.z;
      n = normalize(mat3(x * m, y * m, n) * r);
    }
    if (coat == 1.) { own = vec4(.62, .60, .565, 1.); metal = clear = 0.; rough = .72; light = vec3(0.); f0 = vec3(.04); }
    if (plain > 0.) { dot_ = vec4(pow(own.rgb, vec3(1. / 2.2)), 1.); return; }
    rough = clamp(rough, .045, 1.); float a = rough * rough, nv = max(dot(n, v), 1e-3); vec3 under = own.rgb * (1. - metal) * (1. - clear), c = vec3(0.); f0 = mix(f0, own.rgb, metal);
    vec4 q = shadowOf[0] * vec4(spot + n * reach * .012, 1.), q2 = shadowOf[1] * vec4(spot + n * reach * .012, 1.); vec2 lit = vec2(0.); // by the two lamps that throw the darkest shadows
    for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) {
      vec2 off = .5 + vec2(i, j) * .0035;
      lit += vec2(texture(shadow, vec3(q.xy * .5 + off, q.z * .5 + .4985)), texture(second, vec3(q2.xy * .5 + off, q2.z * .5 + .4985))) / 25.;
    }
    for (int i = 0; i < 4; i++) {
      vec3 to = turn * (lampAt[i].xyz * reach) + middle - spot; float far = length(to), wide = lampAt[i].w * reach; vec3 l = to / far;
      vec3 r = reflect(-v, n), near = dot(to, r) * r - to, l2 = normalize(to + near * clamp(wide / max(length(near), 1e-5), 0., 1.));
      float wrap = clamp(wide / far, 0., .6), nl = clamp((dot(n, l) + wrap * .5) / (1. + wrap * .5), 0., 1.), nl2 = max(dot(n, l2), 0.); vec3 h = normalize(l2 + v);
      float a2 = clamp(a + wide / (3. * far), 0., 1.); vec3 f = f0 + (1. - f0) * pow(1. - max(dot(v, h), 0.), 5.);
      vec3 power = lampHue[i].rgb * lampHue[i].w * reach * reach / (far * far) * (i < 2 ? mix(.28, 1., lit[i]) : 1.);
      c += power * (under / 3.14159 * nl * (1. - f) + f * ggx(max(dot(n, h), 0.), a) * (a / a2) * (a / a2) * seenBy(nl2, nv, a) * nl2);
    }
    vec3 r = reflect(-v, n), f = f0 + (max(vec3(1. - rough), f0) - f0) * pow(1. - nv, 5.); float low = clamp(1. - (spot.z / reach) * .8, 0., 1.);
    c += shade * (under * around(n, 1.) * mix(1., .72, low * clamp(-n.z, 0., 1.)) + around(r, rough) * f * (r.z < 0. ? mix(1., .8, low) : 1.));
    c = toned(max(c + light, 0.));
    float seen = solid == 1 ? 1. : clear > 0. ? mix(1., 1. - .92 * dot(own.rgb, vec3(.3, .59, .11)), clear) : own.a;
    dot_ = vec4(pow(c, vec3(1. / 2.2)) * (clear > 0. ? 1. : seen), seen);
  }`;
  const FLOOR = `#version 300 es
  precision highp float; precision highp sampler2DShadow; in vec3 spot; out vec4 dot_; uniform mat4 shadowOf[2], underOf; uniform sampler2DShadow shadow, second, under; uniform float reach, rest; uniform vec3 middle; uniform vec2 sheet_, falls;
  void main() {
    vec4 q = shadowOf[0] * vec4(spot, 1.), q2 = shadowOf[1] * vec4(spot, 1.), u = underOf * vec4(spot, 1.); vec3 dark = vec3(0.); float turn = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) * 6.283;
    for (int i = 0; i < 24; i++) { float r = sqrt((float(i) + .5) / 24.), a = float(i) * 2.39996 + turn; vec2 d = vec2(cos(a), sin(a)) * r;
      dark += 1. - vec3(texture(shadow, vec3(q.xy * .5 + .5 + d * .065, q.z * .5 + .498)), texture(second, vec3(q2.xy * .5 + .5 + d * .065, q2.z * .5 + .498)), texture(under, vec3(u.xy * .5 + .5 + d * .035, .10))); }
    vec2 side = min(gl_FragCoord.xy, sheet_ - gl_FragCoord.xy) / sheet_.y; float edge = smoothstep(2.1, .9, length(spot.xy - middle.xy) / reach) * smoothstep(0., .12, side.x) * smoothstep(0., .14, side.y);
    dot_ = vec4(0., 0., 0., (1. - pow(max(1. - 1.25 * dot(dark / 24., vec3(falls, rest)), .02), 1. / 2.2)) * edge); // and a little more than that, since what else is lit less there throws less light on it
  }`;
  const DEPTH = "#version 300 es\nprecision highp float; void main() {}";

  function program(gl, corners, dots) {
    const made = gl.createProgram();
    for (const [kind, text] of [[gl.VERTEX_SHADER, corners], [gl.FRAGMENT_SHADER, dots]]) {
      const part = gl.createShader(kind);
      gl.shaderSource(part, text); gl.compileShader(part); gl.attachShader(made, part);
    }
    gl.linkProgram(made);
    if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(gl.getAttachedShaders(made)?.map((part) => gl.getShaderInfoLog(part)).join("") || gl.getProgramInfoLog(made));
    const at = {};
    for (let i = 0; i < gl.getProgramParameter(made, gl.ACTIVE_UNIFORMS); i++) { const name = gl.getActiveUniform(made, i).name; at[name.replace("[0]", "")] = gl.getUniformLocation(made, name); }
    return { made, at };
  }

  // How a picture is moved, turned and scaled over a surface before it's laid on.
  const laid = ({ offset: [x, y] = [0, 0], rotation = 0, scale: [a, b] = [1, 1] } = {}) => [Math.cos(rotation) * a, Math.sin(rotation) * a, 0, -Math.sin(rotation) * b, Math.cos(rotation) * b, 0, x, y, 1];

  class Turning {
    // told: how the picture looks at the model, and the frame of the canvas and its room there, in metres round the middle of the floor. light: what it's lit by.
    constructor(canvas, model, told, light) {
      const gl = (this.gl = canvas.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true }));
      if (!gl || gl.isContextLost()) throw new Error("there's no graphics card to be had for it");
      Object.assign(this, { told, light, model, around: told.around, up: told.up, coat: 0, clip: null, start: 0, was: null, last: null });
      this.shade = program(gl, CORNERS, DOTS); this.ground = program(gl, CORNERS, FLOOR); this.deep = program(gl, CORNERS, DEPTH);
      this.empty = this.texture(null, null, [255, 255, 255, 255]);
      this.build();
      this.maps = [this.depth(1024), this.depth(1024), this.depth(512)];
      const s = told.reach * 2.2;
      this.sheet = gl.createVertexArray(); gl.bindVertexArray(this.sheet); this.pour(0, new Float32Array([-s, -s, 0, s, -s, 0, -s, s, 0, s, s, 0]), 3);
    }

    texture(picture, how, dot) {
      const gl = this.gl, made = gl.createTexture(), set = (what, value) => gl.texParameteri(gl.TEXTURE_2D, what, value), finer = gl.getExtension("EXT_texture_filter_anisotropic");
      gl.bindTexture(gl.TEXTURE_2D, made);
      if (dot) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(dot));
      else { gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, picture); gl.generateMipmap(gl.TEXTURE_2D); }
      set(gl.TEXTURE_WRAP_S, how?.wrapS || gl.REPEAT); set(gl.TEXTURE_WRAP_T, how?.wrapT || gl.REPEAT);
      set(gl.TEXTURE_MIN_FILTER, dot ? gl.NEAREST : gl.LINEAR_MIPMAP_LINEAR); set(gl.TEXTURE_MAG_FILTER, how?.magFilter === gl.NEAREST ? gl.NEAREST : gl.LINEAR);
      if (finer && !dot) set(finer.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      return made;
    }

    depth(size) {
      const gl = this.gl, map = gl.createTexture(), into = gl.createFramebuffer(), set = (what, value) => gl.texParameteri(gl.TEXTURE_2D, what, value);
      gl.bindTexture(gl.TEXTURE_2D, map); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
      set(gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE); set(gl.TEXTURE_MIN_FILTER, gl.LINEAR); set(gl.TEXTURE_MAG_FILTER, gl.LINEAR); set(gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); set(gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, into); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, map, 0); gl.drawBuffers([gl.NONE]); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      return { map, into, size };
    }

    pour(where, data, wide) {
      const gl = this.gl, into = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, into); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); gl.enableVertexAttribArray(where); gl.vertexAttribPointer(where, wide, gl.FLOAT, false, 0, 0);
      return into;
    }

    build() {
      const { file, numbers, pictures } = this.model, gl = this.gl;
      const shown = (file.textures || []).map((t) => this.texture(pictures[t.extensions?.EXT_texture_webp?.source ?? t.source], (file.samplers || [])[t.sampler]));
      const bare = { doubleSided: true, pbrMetallicRoughness: { baseColorFactor: [0.8, 0.8, 0.8, 1], metallicFactor: 0, roughnessFactor: 0.5 } }; // what Blender shows in its pictures where nothing is said
      this.materials = [...(file.materials || []), bare].map((m) => {
        const p = m.pbrMetallicRoughness || {}, more = m.extensions || {}, bright = more.KHR_materials_emissive_strength?.emissiveStrength ?? 1, glass = more.KHR_materials_transmission?.transmissionFactor ?? 0;
        const ior = more.KHR_materials_ior?.ior ?? 1.5, polish = more.KHR_materials_specular || {}, wears = [p.baseColorTexture, p.metallicRoughnessTexture, m.normalTexture, m.emissiveTexture, m.occlusionTexture];
        return {
          base: p.baseColorFactor || [1, 1, 1, 1], parts: [p.metallicFactor ?? 1, p.roughnessFactor ?? 1, m.normalTexture?.scale ?? 1, m.occlusionTexture?.strength ?? 1], glow: (m.emissiveFactor || [0, 0, 0]).map((v) => v * bright),
          gleam: (polish.specularColorFactor || [1, 1, 1]).map((v) => Math.min(v * ((ior - 1) / (ior + 1)) ** 2, 1) * (polish.specularFactor ?? 1)), wears: wears.map((t) => t && shown[t.index]),
          sets: wears.map((t) => t?.extensions?.KHR_texture_transform?.texCoord ?? t?.texCoord ?? 0), maps: wears.flatMap((t) => laid(t?.extensions?.KHR_texture_transform)),
          cut: m.alphaMode === "MASK" ? m.alphaCutoff ?? 0.5 : 0, clear: m.alphaMode === "BLEND" || glass > 0, glass, both: !!m.doubleSided, plain: !!more.KHR_materials_unlit,
        };
      });
      this.meshes = (file.meshes || []).map((mesh) => mesh.primitives.filter((p) => (p.mode ?? 4) === 4).map((p) => {
        const a = p.attributes, at = numbers(a.POSITION), many = at.length / 3, vao = gl.createVertexArray(), all = (i, wide) => { const got = numbers(i); return got.length === many * wide ? got : null; };
        const index = p.indices === undefined ? Uint32Array.from({ length: many }, (_, i) => i) : Uint32Array.from(numbers(p.indices, true));
        const own = { at, facing: a.NORMAL === undefined ? facing(at, index) : numbers(a.NORMAL) };
        gl.bindVertexArray(vao);
        const poured = { at: this.pour(0, own.at, 3), facing: this.pour(1, own.facing, 3) };
        if (a.TEXCOORD_0 !== undefined) this.pour(2, numbers(a.TEXCOORD_0), 2);
        if (a.TEXCOORD_1 !== undefined) this.pour(6, numbers(a.TEXCOORD_1), 2);
        if (a.COLOR_0 !== undefined) this.pour(3, numbers(a.COLOR_0), WIDE[file.accessors[a.COLOR_0].type]);
        if (a.JOINTS_0 !== undefined) { this.pour(4, Float32Array.from(numbers(a.JOINTS_0, true)), 4); this.pour(5, numbers(a.WEIGHTS_0), 4); }
        const faces = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, faces); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
        const shapes = (p.targets || []).map((t) => ({ at: t.POSITION === undefined ? null : all(t.POSITION, 3), facing: t.NORMAL === undefined ? null : all(t.NORMAL, 3) }));
        return { vao, index, faces, lines: null, own, poured, shapes, laid: "", painted: a.COLOR_0 !== undefined, material: this.materials[p.material ?? this.materials.length - 1] };
      }));
      this.nodes = (file.nodes || []).map((n) => ({ ...n, own: [n.translation || [0, 0, 0], n.rotation || [0, 0, 0, 1], n.scale || [1, 1, 1], n.weights || file.meshes?.[n.mesh]?.weights || (this.meshes[n.mesh]?.[0]?.shapes || []).map(() => 0)], now: one() }));
      this.roots = file.scenes[file.scene || 0].nodes;
      this.skins = (file.skins || []).map((skin) => ({ joints: skin.joints, home: skin.inverseBindMatrices === undefined ? null : numbers(skin.inverseBindMatrices), map: gl.createTexture(), mirrored: false }));
      this.clips = (file.animations || []).map((clip) => {
        const tracks = clip.channels.filter((c) => c.target.node !== undefined && ["translation", "rotation", "scale", "weights"].includes(c.target.path)).map((c) => {
          const s = clip.samplers[c.sampler], path = ["translation", "rotation", "scale", "weights"].indexOf(c.target.path);
          return { node: c.target.node, path, times: numbers(s.input), values: numbers(s.output), kind: s.interpolation || "LINEAR", wide: this.nodes[c.target.node].own[path].length };
        });
        const begins = Math.min(...tracks.map((t) => t.times[0])), ends = Math.max(...tracks.map((t) => t.times[t.times.length - 1]));
        return { name: clip.name || "Movement", tracks, begins, seconds: Math.max(ends - begins, 0.001) };
      }).filter((clip) => clip.tracks.length);

      function facing(at, index) {
        const out = new Float32Array(at.length);
        for (let i = 0; i < index.length; i += 3) {
          const [a, b, c] = [index[i] * 3, index[i + 1] * 3, index[i + 2] * 3], u = [0, 1, 2].map((k) => at[b + k] - at[a + k]), v = [0, 1, 2].map((k) => at[c + k] - at[a + k]);
          const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
          for (const p of [a, b, c]) for (let k = 0; k < 3; k++) out[p + k] += n[k];
        }
        return out;
      }
    }

    // --- how it moves -----------------------------------------------------------------------------------------------------------------------

    // Has it do one of its movements by its name, or stand still. It runs into that from whatever it was doing.
    play(name, time) {
      Object.assign(this, { clip: this.clips.find((clip) => clip.name === name) || null, was: this.last, start: time });
    }

    // Where every piece is so many seconds into a movement, or by itself: [how far it's moved, turned and scaled, and how far each of its shapes goes].
    held(clip, at) {
      const out = this.nodes.map((n) => [...n.own]);
      for (const { node, path, times, values, kind, wide } of clip ? clip.tracks : []) {
        let i = 0, end = times.length - 1;
        while (i < end) { const k = (i + end + 1) >> 1; if (times[k] <= clip.begins + at) i = k; else end = k - 1; }
        const j = Math.min(i + 1, times.length - 1), curved = kind === "CUBICSPLINE", step = curved ? 3 * wide : wide, pick = (k) => Array.from(values.subarray(k * step + (curved ? wide : 0), k * step + (curved ? 2 : 1) * wide));
        out[node][path] = kind === "STEP" || i === j ? pick(i) : between(pick(i), pick(j), Math.min(Math.max((clip.begins + at - times[i]) / (times[j] - times[i]), 0), 1), path === 1);
      }
      return out;
    }

    pose(time) {
      const { clip } = this, t = Math.max(time - this.start, 0) / 1000, soon = t / SWITCH, gl = this.gl;
      let now;
      if (!clip || this.told.closes[clip.name] !== false) now = this.held(clip, clip ? t % clip.seconds : 0);
      else {
        const k = t % (clip.seconds + STAY + BACK), back = (k - clip.seconds - STAY) / BACK;
        now = this.held(clip, Math.min(k, clip.seconds));
        if (back > 0) now = mixed(now, this.held(clip, 0), smooth(back));
      }
      if (this.was && soon < 1) now = mixed(this.was, now, smooth(soon));
      this.last = now;
      const walk = (i, above) => { const n = this.nodes[i]; n.now = mul(above, n.matrix || placed(...now[i])); n.goes = now[i][3]; (n.children || []).forEach((c) => walk(c, n.now)); };
      const [x, y, z] = this.told.foot;
      this.roots.forEach((i) => walk(i, mul([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, -z, 1], upright)));
      for (const skin of this.skins) {
        const rows = new Float32Array(skin.joints.length * 16);
        skin.joints.forEach((j, i) => rows.set(skin.home ? mul(this.nodes[j].now, skin.home.subarray(i * 16, i * 16 + 16)) : this.nodes[j].now, i * 16));
        skin.mirrored = mirrored(rows);
        gl.bindTexture(gl.TEXTURE_2D, skin.map); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 4, skin.joints.length, 0, gl.RGBA, gl.FLOAT, rows);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      }
      return soon < 1 || !!clip;
    }

    // Moves the corners of a part as far as each of its shapes goes, such as a blink.
    shape(part, goes) {
      const gl = this.gl;
      if (!part.shapes.length || part.laid === String(goes)) return;
      part.laid = String(goes);
      for (const what of ["at", "facing"]) {
        const out = part.own[what].slice();
        part.shapes.forEach((shape, i) => { const by = shape[what], much = goes[i]; if (by && much) for (let k = 0; k < out.length; k++) out[k] += much * by[k]; });
        gl.bindBuffer(gl.ARRAY_BUFFER, part.poured[what]); gl.bufferSubData(gl.ARRAY_BUFFER, 0, out);
      }
    }

    // --- one picture of it ------------------------------------------------------------------------------------------------------------------

    // How large it may be so that all of it stays in its room from this side. 1 is as large as in its picture.
    fits(right, over, back) {
      const { far, room, hull, hulls } = this.told, points = (this.clip && hulls[this.clip.name]) || hull, ends = [0, 0, 0, 0];
      for (let i = 0; i < points.length; i += 3) {
        const p = [points[i], points[i + 1], points[i + 2]], grow = far / Math.max(far - dot3(p, back), far * 0.05), x = dot3(p, right) * grow, y = dot3(p, over) * grow;
        ends[0] = Math.min(ends[0], x); ends[1] = Math.min(ends[1], y); ends[2] = Math.max(ends[2], x); ends[3] = Math.max(ends[3], y);
      }
      return Math.min(1, ...ends.map((end, i) => (end ? room[i] / end : 1)));
    }

    // Every piece of it, with what it wears.
    each(using, clear, draw) {
      const gl = this.gl;
      for (const node of this.nodes) {
        if (node.mesh === undefined) continue;
        const skin = this.skins[node.skin];
        for (const part of this.meshes[node.mesh]) {
          if (clear !== null && part.material.clear !== clear) continue;
          this.shape(part, node.goes);
          gl.uniformMatrix4fv(using.at.place, false, node.now); gl.uniform1i(using.at.bent, skin ? 1 : 0); gl.frontFace((skin ? skin.mirrored : mirrored(node.now)) ? gl.CW : gl.CCW);
          gl.activeTexture(gl.TEXTURE7); gl.bindTexture(gl.TEXTURE_2D, skin ? skin.map : this.empty); gl.uniform1i(using.at.joints, 7);
          gl.bindVertexArray(part.vao);
          if (!part.painted) gl.vertexAttrib4f(3, 1, 1, 1, 1);
          draw(part);
        }
      }
    }

    // Draws it as it is at this moment. Gives back whether it goes on moving by itself.
    draw(time) {
      const gl = this.gl, { frame: [l, f, r, t], far, reach, tall } = this.told, middle = [0, 0, tall / 2], { drawingBufferWidth: wide, drawingBufferHeight: high } = gl; // a browser may give fewer dots than it was asked for
      const more = this.pose(time), a = this.around * Math.PI / 180, e = this.up * Math.PI / 180, n = far / 60, z = far * 12;
      const right = [Math.cos(a), Math.sin(a), 0], back = [Math.sin(a) * Math.cos(e), -Math.cos(a) * Math.cos(e), Math.sin(e)], over = [-Math.sin(a) * Math.sin(e), Math.cos(a) * Math.sin(e), Math.cos(e)];
      const view = [right[0], over[0], back[0], 0, right[1], over[1], back[1], 0, right[2], over[2], back[2], 0, 0, 0, -far, 1], large = this.fits(right, over, back);
      const lens = [2 * far * large / (r - l), 0, 0, 0, 0, 2 * far * large / (t - f), 0, 0, (r + l) / (r - l), (t + f) / (t - f), -(z + n) / (z - n), -1, 0, 0, -2 * z * n / (z - n), 0];
      const looks = mul(lens, view), turn = [Math.cos(a), Math.sin(a), 0, -Math.sin(a), Math.cos(a), 0, 0, 0, 1], w = reach * 1.6;
      const seenFrom = (lamp) => { // everything as it lies for one of the lamps, all of it far enough away to be seen without perspective
        const long = Math.hypot(lamp[0], lamp[1], lamp[2]), d = [turn[0] * lamp[0] + turn[3] * lamp[1], turn[1] * lamp[0] + turn[4] * lamp[1], lamp[2]].map((v) => v / long), flat = Math.hypot(d[0], d[1]);
        const s = flat < 1e-3 ? [1, 0, 0] : [-d[1] / flat, d[0] / flat, 0], u = [d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0]];
        return [s[0] / w, u[0] / w, -d[0] / w / 1.6, 0, s[1] / w, u[1] / w, -d[1] / w / 1.6, 0, s[2] / w, u[2] / w, -d[2] / w / 1.6, 0, -dot3(s, middle) / w, -dot3(u, middle) / w, dot3(d, middle) / w / 1.6, 1];
      };
      const shadowOf = this.light.lamps.slice(0, 2).map(seenFrom);
      const underOf = [1 / w, 0, 0, 0, 0, 1 / w, 0, 0, 0, 0, 2 / reach, 0, 0, 0, -1, 1]; // from right below, whatever is near the floor
      gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.useProgram(this.deep.made);
      for (const [i, seen] of [...shadowOf, underOf].entries()) {
        const map = this.maps[i];
        gl.bindFramebuffer(gl.FRAMEBUFFER, map.into); gl.viewport(0, 0, map.size, map.size); gl.clear(gl.DEPTH_BUFFER_BIT); gl.uniformMatrix4fv(this.deep.at.look, false, seen);
        this.each(this.deep, null, (part) => gl.drawElements(gl.TRIANGLES, part.index.length, gl.UNSIGNED_INT, 0));
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, wide, high); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      this.maps.forEach(({ map }, i) => { gl.activeTexture(gl.TEXTURE8 + i); gl.bindTexture(gl.TEXTURE_2D, map); });
      if (this.up > 0) this.floor(looks, shadowOf.flat(), underOf, middle, wide, high);
      this.wear(looks, shadowOf.flat(), turn, middle, back.map((v) => v * far));
      gl.bindVertexArray(null);
      return more;
    }

    // Its shadow on the page.
    floor(looks, shadowOf, underOf, middle, wide, high) {
      const gl = this.gl, { made, at } = this.ground;
      gl.useProgram(made); gl.uniformMatrix4fv(at.look, false, looks); gl.uniformMatrix4fv(at.place, false, one()); gl.uniform1i(at.bent, 0); gl.uniformMatrix4fv(at.shadowOf, false, shadowOf); gl.uniformMatrix4fv(at.underOf, false, underOf);
      ["shadow", "second", "under"].forEach((name, i) => gl.uniform1i(at[name], 8 + i)); gl.uniform1i(at.joints, 7); gl.uniform1f(at.reach, this.told.reach);
      const [first, second, ...others] = this.light.floor; gl.uniform2f(at.falls, first, second); gl.uniform1f(at.rest, others.reduce((a, b) => a + b, 0) + UNDER); gl.uniform2f(at.sheet_, wide, high); gl.uniform3fv(at.middle, middle);
      gl.bindVertexArray(this.sheet); gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.depthMask(true); gl.disable(gl.BLEND);
    }

    // The model in its colours, in clay, or in clay with the edges of its triangles.
    wear(looks, shadowOf, turn, middle, eye) {
      const gl = this.gl, { made, at } = this.shade, { lamps, hues, dome, soft } = this.light, full = (rows) => Array.from({ length: 4 }, (_, i) => rows[Math.min(i, rows.length - 1)]).flat();
      gl.useProgram(made); gl.uniformMatrix4fv(at.look, false, looks); gl.uniformMatrix4fv(at.shadowOf, false, shadowOf); gl.uniformMatrix3fv(at.turn, false, turn); gl.uniform3fv(at.eye, eye); gl.uniform3fv(at.middle, middle);
      gl.uniform4fv(at.lampAt, full(lamps)); gl.uniform4fv(at.lampHue, full([...hues, [0, 0, 0, 0]])); gl.uniform4fv(at.dome, full(dome)); gl.uniform3fv(at.soft, soft.flat());
      gl.uniform1f(at.reach, this.told.reach); gl.uniform1i(at.shadow, 8); gl.uniform1i(at.second, 9); ["paint", "shine", "bumps", "glows", "dims"].forEach((name, i) => gl.uniform1i(at[name], i));
      const clay = this.coat > 0, piece = (part) => {
        const m = part.material;
        gl.uniform4fv(at.base, m.base); gl.uniform3fv(at.glow, m.glow); gl.uniform3fv(at.gleam, m.gleam); gl.uniform4fv(at.parts, m.parts); gl.uniform1f(at.cut, m.cut); gl.uniform1f(at.glass, m.glass); gl.uniform1i(at.solid, m.clear && !clay ? 0 : 1);
        gl.uniform1f(at.coat, clay ? 1 : 0); gl.uniform1f(at.plain, m.plain && !clay ? 1 : 0); gl.uniform1iv(at.worn, m.wears.map((map) => (map ? 1 : 0))); gl.uniform1iv(at.sets, m.sets); gl.uniformMatrix3fv(at.maps, false, m.maps);
        m.wears.forEach((map, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, map || this.empty); });
        if (m.both) gl.disable(gl.CULL_FACE); else gl.enable(gl.CULL_FACE);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, part.faces); gl.drawElements(gl.TRIANGLES, part.index.length, gl.UNSIGNED_INT, 0);
      };
      gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1); this.each(this.shade, clay ? null : false, piece); gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      if (!clay) { gl.depthMask(false); this.each(this.shade, true, piece); gl.depthMask(true); }
      if (this.coat === 2) { gl.uniform1f(at.coat, 2); this.each(this.shade, null, (part) => this.edges(part)); }
    }

    edges(part) {
      const gl = this.gl, { index } = part;
      if (!part.lines) {
        const out = new Uint32Array(index.length * 2);
        for (let k = 0; k < index.length; k += 3) out.set([index[k], index[k + 1], index[k + 1], index[k + 2], index[k + 2], index[k]], k * 2);
        part.lines = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, part.lines); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, out, gl.STATIC_DRAW);
      }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, part.lines); gl.drawElements(gl.LINES, index.length * 2, gl.UNSIGNED_INT, 0); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, part.faces);
    }
  }
  window.showTurning = { opened, Turning };
})();
