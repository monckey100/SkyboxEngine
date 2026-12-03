import de.vectorflare.skyboxengine.skybox.baked.scripts.WeatherColors;
/** prints the plugin's own colours for the simulator: mode T clock show, then az el pairs */
public class SkyCols {
    public static void main(String[] a) {
        double[][] f = new double[(a.length - 4) / 2][2];
        for (int i = 4; i < a.length; i++) f[(i - 4) / 2][i % 2] = Double.parseDouble(a[i]);
        int[] out = new int[WeatherColors.COUNT];
        new WeatherColors(Integer.parseInt(a[0]), Long.parseLong(a[1]), Double.parseDouble(a[2]), Integer.parseInt(a[3])).fill(out, f);
        StringBuilder s = new StringBuilder();
        for (int c : out) s.append(String.format("%06x ", c));
        System.out.println(s);
    }
}
