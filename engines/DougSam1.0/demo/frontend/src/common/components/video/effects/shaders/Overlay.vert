#version 300 es
layout(location = 0) in vec4 aPosition;
layout(location = 1) in vec2 aTexCoord;

out vec2 vTexCoord;

void main() {
  // Rotate texture 90 degrees clockwise
  vTexCoord = vec2(1.0f - aTexCoord.t, aTexCoord.s);
  gl_Position = aPosition;
}