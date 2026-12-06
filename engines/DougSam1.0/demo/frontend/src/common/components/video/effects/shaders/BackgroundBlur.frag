#version 300 es
precision mediump float;

in vec2 vTexCoord;

uniform sampler2D uSampler;
uniform vec2 uSize;
uniform int uBlurRadius;

out vec4 fragColor;

void main() {
  vec2 texOffset = 1.0f / uSize;
  // texel color
  vec3 color = texture(uSampler, vTexCoord).rgb;
  float sampleCount = 0.0f;

  // sample the surrounding pixels based on the blur radius
  for(int x = -uBlurRadius; x <= uBlurRadius; x++) {
    for(int y = -uBlurRadius; y <= uBlurRadius; y++) {
      vec2 offset = vec2(float(x), float(y)) * texOffset;
      color += texture(uSampler, vTexCoord + offset).rgb;
      sampleCount += 1.0f;
    }
  }

  // average the colors of the sampled pixels
  color /= sampleCount;
  fragColor = vec4(color, 1.0f);
}