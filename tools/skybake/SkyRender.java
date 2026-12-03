import java.nio.*;
import java.nio.file.*;
import java.util.*;
import org.lwjgl.BufferUtils;
import org.lwjgl.glfw.GLFW;
import org.lwjgl.opengl.*;

/** Renders sky faces: frag.glsl jobs.txt outDir skyId ss t0 dt frames r g b a
 *  jobs.txt lines: name W H p0x p0y p0z e1x e1y e1z e2x e2y e2z. Writes outDir/name/fNNNN.png (RGBA). */
public class SkyRender {
    public static void main(String[] a) throws Exception {
        String frag = Files.readString(Path.of(a[0]));
        List<String> jobs = Files.readAllLines(Path.of(a[1]));
        Path out = Path.of(a[2]);
        int sky = Integer.parseInt(a[3]), ss = Integer.parseInt(a[4]);
        double t0 = Double.parseDouble(a[5]), dt = Double.parseDouble(a[6]);
        int n = Integer.parseInt(a[7]);
        float[] base = { Float.parseFloat(a[8]), Float.parseFloat(a[9]), Float.parseFloat(a[10]), Float.parseFloat(a[11]) };
        GLFW.glfwInit(); GLFW.glfwWindowHint(GLFW.GLFW_VISIBLE, GLFW.GLFW_FALSE);
        GLFW.glfwWindowHint(GLFW.GLFW_CONTEXT_VERSION_MAJOR, 3); GLFW.glfwWindowHint(GLFW.GLFW_CONTEXT_VERSION_MINOR, 3);
        GLFW.glfwWindowHint(GLFW.GLFW_OPENGL_PROFILE, GLFW.GLFW_OPENGL_CORE_PROFILE); GLFW.glfwWindowHint(GLFW.GLFW_OPENGL_FORWARD_COMPAT, GLFW.GLFW_TRUE);
        long w = GLFW.glfwCreateWindow(64, 64, "skyrender", 0, 0); GLFW.glfwMakeContextCurrent(w); GL.createCapabilities();
        int v = GL20C.glCreateShader(GL20C.GL_VERTEX_SHADER);
        GL20C.glShaderSource(v, "#version 330\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.0-1.0,0.0,1.0);}"); GL20C.glCompileShader(v);
        int f = GL20C.glCreateShader(GL20C.GL_FRAGMENT_SHADER); GL20C.glShaderSource(f, frag); GL20C.glCompileShader(f);
        if (GL20C.glGetShaderi(f, GL20C.GL_COMPILE_STATUS) != 1) throw new RuntimeException(GL20C.glGetShaderInfoLog(f));
        int p = GL20C.glCreateProgram(); GL20C.glAttachShader(p, v); GL20C.glAttachShader(p, f); GL20C.glLinkProgram(p);
        if (GL20C.glGetProgrami(p, GL20C.GL_LINK_STATUS) != 1) throw new RuntimeException(GL20C.glGetProgramInfoLog(p));
        GL20C.glUseProgram(p);
        int vao = GL30C.glGenVertexArrays(); GL30C.glBindVertexArray(vao);
        GL20C.glUniform1i(GL20C.glGetUniformLocation(p, "SKY"), sky);
        GL20C.glUniform1f(GL20C.glGetUniformLocation(p, "SS"), ss);
        GL20C.glUniform4f(GL20C.glGetUniformLocation(p, "BaseColorU"), base[0], base[1], base[2], base[3]);
        for (String job : jobs) {
            if (job.isBlank()) continue;
            String[] s = job.trim().split("\\s+");
            String name = s[0]; int W = Integer.parseInt(s[1]), H = Integer.parseInt(s[2]);
            float[] q = new float[9]; for (int i = 0; i < 9; i++) q[i] = Float.parseFloat(s[3 + i]);
            int RW = W * ss, RH = H * ss;
            GL20C.glUniform2f(GL20C.glGetUniformLocation(p, "ScreenSize"), RW, RH);
            int fbo = GL30C.glGenFramebuffers(); GL30C.glBindFramebuffer(GL30C.GL_FRAMEBUFFER, fbo);
            int tex = GL11C.glGenTextures(); GL11C.glBindTexture(GL11C.GL_TEXTURE_2D, tex);
            GL11C.glTexImage2D(GL11C.GL_TEXTURE_2D, 0, GL30C.GL_RGBA32F, RW, RH, 0, GL11C.GL_RGBA, GL11C.GL_FLOAT, (FloatBuffer) null);
            GL30C.glFramebufferTexture2D(GL30C.GL_FRAMEBUFFER, GL30C.GL_COLOR_ATTACHMENT0, GL11C.GL_TEXTURE_2D, tex, 0);
            GL11C.glViewport(0, 0, RW, RH);
            GL20C.glUniform3f(GL20C.glGetUniformLocation(p, "P0"), q[0], q[1], q[2]);
            GL20C.glUniform3f(GL20C.glGetUniformLocation(p, "E1"), q[3], q[4], q[5]);
            GL20C.glUniform3f(GL20C.glGetUniformLocation(p, "E2"), q[6], q[7], q[8]);
            GL20C.glUniform2f(GL20C.glGetUniformLocation(p, "RES"), W, H);
            Path dir = out.resolve(name); Files.createDirectories(dir);
            FloatBuffer b = BufferUtils.createFloatBuffer(RW * RH * 4);
            for (int k = 0; k < n; k++) {
                GL20C.glUniform1f(GL20C.glGetUniformLocation(p, "GameTime"), (float) (t0 + dt * k));
                GL11C.glDrawArrays(GL11C.GL_TRIANGLES, 0, 3); GL11C.glFinish();
                b.clear(); GL11C.glReadPixels(0, 0, RW, RH, GL11C.GL_RGBA, GL11C.GL_FLOAT, b);
                java.awt.image.BufferedImage img = new java.awt.image.BufferedImage(W, H, java.awt.image.BufferedImage.TYPE_INT_ARGB);
                for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
                    double[] c = new double[4];
                    for (int sy = 0; sy < ss; sy++) for (int sx = 0; sx < ss; sx++) {
                        int i = (((H - 1 - y) * ss + sy) * RW + x * ss + sx) * 4;
                        for (int ch = 0; ch < 4; ch++) c[ch] += Math.max(0, Math.min(1, b.get(i + ch)));
                    }
                    double qd = 255.0 / (ss * ss);
                    int A = (int) (c[3] * qd + .5), R = (int) (c[0] * qd + .5), G = (int) (c[1] * qd + .5), B = (int) (c[2] * qd + .5);
                    img.setRGB(x, y, (A << 24) | (R << 16) | (G << 8) | B);
                }
                javax.imageio.ImageIO.write(img, "png", dir.resolve(String.format("f%04d.png", k)).toFile());
            }
            GL30C.glDeleteFramebuffers(fbo); GL11C.glDeleteTextures(tex);
        }
        System.out.println("rendered " + jobs.size() + " faces x " + n + " frames");
        GLFW.glfwTerminate();
    }
}
