#version 450
layout(push_constant) uniform PC {
    float angle;
} pc;

layout(location = 0) out vec3 outColor;

const vec2 pos[3] = vec2[](
    vec2( 0.0, -0.65),
    vec2( 0.65,  0.55),
    vec2(-0.65,  0.55)
);

const vec3 col[3] = vec3[](
    vec3(1.0, 0.15, 0.25),
    vec3(0.15, 1.0, 0.35),
    vec3(0.20, 0.55, 1.0)
);

void main() {
    vec2 p = pos[gl_VertexIndex];
    float c = cos(pc.angle);
    float s = sin(pc.angle);
    vec2 r = vec2(p.x * c - p.y * s, p.x * s + p.y * c);
    gl_Position = vec4(r, 0.0, 1.0);
    outColor = col[gl_VertexIndex];
}