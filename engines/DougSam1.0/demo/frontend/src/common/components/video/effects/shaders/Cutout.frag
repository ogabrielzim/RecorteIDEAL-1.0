#version 300 es
precision mediump float;

in vec2 vTexCoord;

uniform sampler2D uSampler;
uniform float uContrast;
uniform int uNumMasks;
uniform sampler2D uMaskTexture0;
uniform sampler2D uMaskTexture1;
uniform sampler2D uMaskTexture2;

out vec4 fragColor;

vec3 applySepia(vec4 color) {
  float gray = dot(color.rgb, vec3(0.3, 0.59, 0.11));
  vec3 sepia = vec3(gray) * vec3(1.2, 1.0, 0.8);
  sepia.r = min(sepia.r, 1.0);
  sepia.g = min(sepia.g, 1.0);
  sepia.b = min(sepia.b, 1.0);

  return sepia;
}

void main() {
  vec4 color = texture(uSampler, vTexCoord);

  vec4 color1 = vec4(0.0f);
  vec4 color2 = vec4(0.0f);
  vec4 color3 = vec4(0.0f);

  if(uNumMasks > 0) {
    color1 = texture(uMaskTexture0, vec2(vTexCoord.y, vTexCoord.x));
  }
  if(uNumMasks > 1) {
    color2 = texture(uMaskTexture1, vec2(vTexCoord.y, vTexCoord.x));
  }
  if(uNumMasks > 2) {
    color3 = texture(uMaskTexture2, vec2(vTexCoord.y, vTexCoord.x));
  }

  bool overlap = (color1.r > 0.0f || color2.r > 0.0f || color3.r > 0.0f);
  if(overlap) {    
    if (uContrast == 0.0) {
      color = vec4(applySepia(color), color.a);
    } else {
      color.rgb = ((color.rgb - 0.5) * max(uContrast, 0.0)) + 0.5;   
    }
    fragColor = color;
  } else {
    fragColor = vec4(0.0f);
  }
}