import * as THREE from 'three';

/**
 * TaperedTube — a tube mesh whose ring positions can be rewritten in place
 * every frame from a moving polyline, with a per-point radius. Used for the
 * player's serpentine body, which used to be a chain of separate spheres
 * (reads as a string of beads, not one continuous animal) and for the naga
 * captives' coil (previously three stacked, disconnected tori).
 *
 * Frames use a simple stable normal (`up × tangent`) rather than a full
 * Frenet/parallel-transport walk — the bodies this draws stay close to the
 * ground plane, so the near-vertical-tangent degenerate case this skips
 * never actually occurs in play.
 */
export class TaperedTube {
  readonly geometry: THREE.BufferGeometry;
  private readonly positions: Float32Array;
  private readonly normals: Float32Array;
  private readonly ringVerts: number;

  constructor(private readonly pointCount: number, private readonly radialSegments = 8) {
    this.ringVerts = radialSegments + 1;
    this.positions = new Float32Array(pointCount * this.ringVerts * 3);
    this.normals = new Float32Array(pointCount * this.ringVerts * 3);

    const uvs = new Float32Array(pointCount * this.ringVerts * 2);
    for (let i = 0; i < pointCount; i++) {
      for (let j = 0; j <= radialSegments; j++) {
        const idx = (i * this.ringVerts + j) * 2;
        uvs[idx] = i / (pointCount - 1);
        uvs[idx + 1] = j / radialSegments;
      }
    }

    const indices: number[] = [];
    for (let i = 0; i < pointCount - 1; i++) {
      for (let j = 0; j < radialSegments; j++) {
        const a = i * this.ringVerts + j;
        const b = (i + 1) * this.ringVerts + j;
        const c = (i + 1) * this.ringVerts + j + 1;
        const d = i * this.ringVerts + j + 1;
        indices.push(a, d, b, b, d, c);
      }
    }

    this.geometry = new THREE.BufferGeometry();
    this.geometry.setAttribute('position', new THREE.BufferAttribute(this.positions, 3));
    this.geometry.setAttribute('normal', new THREE.BufferAttribute(this.normals, 3));
    this.geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    this.geometry.setIndex(indices);
  }

  /** Rewrite every ring to follow `points` (world space), tapering to `radii`. */
  update(points: THREE.Vector3[], radii: number[]): void {
    const n = this.pointCount;
    const up = TaperedTube.up;
    const tangent = TaperedTube.tangent;
    const normal = TaperedTube.normal;
    const binormal = TaperedTube.binormal;

    for (let i = 0; i < n; i++) {
      const p = points[i];
      const prev = points[Math.max(0, i - 1)];
      const next = points[Math.min(n - 1, i + 1)];
      tangent.subVectors(next, prev);
      if (tangent.lengthSq() < 1e-8) tangent.set(1, 0, 0); else tangent.normalize();

      normal.crossVectors(up, tangent);
      if (normal.lengthSq() < 1e-6) normal.set(1, 0, 0); else normal.normalize();
      binormal.crossVectors(tangent, normal).normalize();

      const r = radii[i];
      for (let j = 0; j <= this.radialSegments; j++) {
        const theta = (j / this.radialSegments) * Math.PI * 2;
        const c = Math.cos(theta), s = Math.sin(theta);
        const nx = normal.x * c + binormal.x * s;
        const ny = normal.y * c + binormal.y * s;
        const nz = normal.z * c + binormal.z * s;

        const vi = (i * this.ringVerts + j) * 3;
        this.positions[vi] = p.x + nx * r;
        this.positions[vi + 1] = p.y + ny * r;
        this.positions[vi + 2] = p.z + nz * r;
        this.normals[vi] = nx;
        this.normals[vi + 1] = ny;
        this.normals[vi + 2] = nz;
      }
    }

    (this.geometry.getAttribute('position') as THREE.BufferAttribute).needsUpdate = true;
    (this.geometry.getAttribute('normal') as THREE.BufferAttribute).needsUpdate = true;
    this.geometry.computeBoundingSphere();
  }

  private static readonly up = new THREE.Vector3(0, 1, 0);
  private static readonly tangent = new THREE.Vector3();
  private static readonly normal = new THREE.Vector3();
  private static readonly binormal = new THREE.Vector3();
}

/** One-shot variant for geometry that never changes after construction (the naga coil). */
export function buildStaticTube(points: THREE.Vector3[], radii: number[], radialSegments = 8): THREE.BufferGeometry {
  const tube = new TaperedTube(points.length, radialSegments);
  tube.update(points, radii);
  return tube.geometry;
}
