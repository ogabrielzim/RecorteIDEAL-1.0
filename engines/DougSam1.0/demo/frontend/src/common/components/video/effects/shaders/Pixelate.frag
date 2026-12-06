#version 300 es
precision mediump float;

in vec2 vTexCoord;

uniform sampler2D uSampler;
uniform mediump vec2 uSize;
uniform lowp float uBlockSize;

out vec4 fragColor;

void main() {
  vec2 uv = vTexCoord.xy;
  float dx = uBlockSize / uSize.x;
  float dy = uBlockSize / uSize.y;

  // Sample from 2 places to get a better average texel color
  vec2 sampleCoord = (vec2(dx * floor((uv.x / dx)), dy * floor((uv.y / dy))) +
    vec2(dx * ceil((uv.x / dx)), dy * ceil((uv.y / dy)))) / 2.0f;

  vec4 frameColor = texture(uSampler, sampleCoord);
  fragColor = frameColor;
}