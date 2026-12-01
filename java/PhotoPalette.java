import java.util.Arrays;
import java.util.Comparator;
import java.util.stream.IntStream;

public class PhotoPalette {
    public static void main(String[] args) throws Exception {
        byte[] pixels = System.in.readNBytes(96 * 96 * 3 + 1);
        if (pixels.length != 96 * 96 * 3) {
            throw new IllegalArgumentException("Expected a 96 by 96 RGB sample");
        }
        int[] counts = new int[512];
        int[][] sums = new int[512][3];
        for (int i = 0; i < pixels.length; i += 3) {
            int red = pixels[i] & 255;
            int green = pixels[i + 1] & 255;
            int blue = pixels[i + 2] & 255;
            int bin = (red >> 5) * 64 + (green >> 5) * 8 + (blue >> 5);
            counts[bin]++;
            sums[bin][0] += red;
            sums[bin][1] += green;
            sums[bin][2] += blue;
        }
        IntStream.range(0, counts.length).boxed()
            .filter(bin -> counts[bin] > 0)
            .sorted(Comparator.<Integer>comparingInt(bin -> counts[bin]).reversed()
                .thenComparingInt(Integer::intValue))
            .limit(5)
            .forEach(bin -> {
                int[] rgb = Arrays.stream(sums[bin]).map(sum -> sum / counts[bin]).toArray();
                System.out.printf("#%02X%02X%02X%n", rgb[0], rgb[1], rgb[2]);
            });
    }
}
