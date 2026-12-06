#version 300 es
precision lowp float;

in vec2 vTexCoord;
uniform int uNumMasks;
uniform vec3 uBgColor;
uniform sampler2D uMaskTexture0;
uniform sampler2D uMaskTexture1;
uniform sampler2D uMaskTexture2;

out vec4 fragColor;

void main() {
  vec4 finalColor = vec4(0.0f, 0.0f, 0.0f, 0.0f);
  float totalMaskValue = 0.0f;

  if(uNumMasks > 0) {
    float maskValue0 = texture(uMaskTexture0, vec2(vTexCoord.y, vTexCoord.x)).r;
    totalMaskValue += maskValue0;
  }
  if(uNumMasks > 1) {
    float maskValue1 = texture(uMaskTexture1, vec2(vTexCoord.y, vTexCoord.x)).r;
    totalMaskValue += maskValue1;
  }
  if(uNumMasks > 2) {
    float maskValue2 = texture(uMaskTexture2, vec2(vTexCoord.y, vTexCoord.x)).r;
    totalMaskValue += maskValue2;
  }

  if(totalMaskValue > 0.0f) {
    finalColor = vec4(uBgColor, 1.0f);
  } else {
    finalColor.a = 0.0f;
  }
  fragColor = finalColor;
}