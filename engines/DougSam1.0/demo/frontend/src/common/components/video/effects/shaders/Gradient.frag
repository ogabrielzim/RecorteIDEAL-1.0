#version 300 es
precision mediump float;
precision mediump sampler3D;

in vec2 vTexCoord;

uniform sampler2D uSampler;
uniform sampler3D uColorGradeLUT;
uniform mediump vec2 uSize;

out vec4 fragColor;

void main() {

  // texel color
  vec3 color = texture(uSampler, vTexCoord).rgb;
  vec3 gradedColor = texture(uColorGradeLUT, color).rgb;
  fragColor = vec4(gradedColor, 1);
}