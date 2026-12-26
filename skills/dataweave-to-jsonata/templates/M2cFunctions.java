import com.dashjoin.jsonata.Jsonata;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.time.temporal.Temporal;
import java.time.temporal.TemporalAccessor;
import java.time.temporal.TemporalAmount;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * Functions that JSONata lacks, or computes differently from DataWeave. Shared by all projects: add only generic ones.
 * scaffold.py adds the package, "implements JsonataFrameBinding" and @Named("dw");
 * the route then uses frameBinding=#dw on the jsonata URI.
 */
public class M2cFunctions {

    public void bindToFrame(Jsonata.Frame frame) {
        frame.bind("dwRound", (Object n) -> n == null ? null : number(dec(n).setScale(0, RoundingMode.HALF_UP)));
        frame.bind("dwScale", (Object n, Object s) -> n == null ? null : number(dec(n).setScale(dec(s).intValue(), RoundingMode.HALF_UP)));
        frame.bind("dwMul", (Object a, Object b) -> number(dec(a).multiply(dec(b))));
        frame.bind("dwSum", (Object l) -> number(list(l).stream().map(M2cFunctions::dec).reduce(BigDecimal.ZERO, BigDecimal::add)));
        frame.bind("dwUri", (Object s) -> uri((String) s));
        // DataWeave counts UTF-16 units: an emoji is 2 long, and half of one is written "?"
        frame.bind("dwLen", (Object s) -> s == null ? null : ((String) s).length());
        frame.bind("dwLeft", (Object s, Object n) -> s == null ? null : new String(((String) s).substring(0, Math.min(((String) s).length(), Math.max(0, dec(n).intValue()))).getBytes(StandardCharsets.UTF_8), StandardCharsets.UTF_8));
        frame.bind("dwUuid", () -> UUID.randomUUID().toString());
        frame.bind("dwHex", (Object s) -> hex(bytes(s)).toUpperCase(Locale.ROOT));
        frame.bind("dwScan", (Object s, Object re) -> scan((String) s, (String) re));
        frame.bind("dwCase", (Object how, Object s) -> changeCase((String) how, (String) s));
        frame.bind("dwMath", (Object f, Object n) -> math((String) f, dec(n).doubleValue()));
        frame.bind("dwBetween", (Object a, Object b) -> Period.between(LocalDate.parse((String) b), LocalDate.parse((String) a)).toString());
        frame.bind("dwHash", (Object algo, Object s) -> digest((String) algo, bytes(s)));
        fn3(frame, "dwHmac", (algo, key, s) -> hmac((String) algo, bytes(key), bytes(s)));
        fn3(frame, "dwFormat", (n, pattern, locale) -> {
            var f = new DecimalFormat((String) pattern, DecimalFormatSymbols.getInstance(Locale.forLanguageTag((String) locale)));
            f.setRoundingMode(java.math.RoundingMode.HALF_UP);   // as DataWeave; Java's default gives 0.12 for 0.125
            return f.format(dec(n));
        });
        fn3(frame, "dwDate", (s, in, out) -> format(out).format(format(in).parse((String) s)));
        fn3(frame, "dwZone", (s, zone, out) -> format(out).format(OffsetDateTime.parse((String) s).atZoneSameInstant(ZoneId.of((String) zone))));
        fn3(frame, "dwPlus", (s, amount, out) -> format(out).format((TemporalAccessor) plus((String) s, (String) amount)));
    }

    private interface F3 { Object apply(Object a, Object b, Object c) throws Exception; }

    private static void fn3(Jsonata.Frame frame, String name, F3 f) {
        frame.bind(name, new Jsonata.JFunction((input, args) -> {
            try {
                return args.get(0) == null ? null : f.apply(args.get(0), args.get(1), args.get(2));
            } catch (Exception e) {
                throw new IllegalArgumentException(name + ": " + e.getMessage(), e);
            }
        }, null));
    }

    static BigDecimal dec(Object n) {
        return n instanceof BigDecimal b ? b : new BigDecimal(n.toString());
    }

    /** Returns an integer when possible, as DataWeave does when writing JSON. */
    static Object number(BigDecimal d) {
        BigDecimal s = d.stripTrailingZeros();
        if (s.scale() <= 0 && s.precision() - s.scale() <= 18) return s.longValueExact();
        return s.doubleValue();
    }

    private static List<?> list(Object o) {
        return o == null ? List.of() : o instanceof List<?> l ? l : List.of(o);
    }

    private static byte[] bytes(Object s) { return s.toString().getBytes(StandardCharsets.UTF_8); }

    /** Like encodeURI: keeps the reserved characters of a URL. */
    private static String uri(String s) {
        StringBuilder out = new StringBuilder();
        for (byte b : s.getBytes(StandardCharsets.UTF_8)) {
            char c = (char) (b & 0xff);
            boolean keep = c < 128 && (Character.isLetterOrDigit(c) || ";,/?:@&=+$-_.!~*'()#".indexOf(c) >= 0);
            out.append(keep ? String.valueOf(c) : String.format("%%%02X", (int) c));
        }
        return out.toString();
    }

    private static String hex(byte[] b) { return HexFormat.of().formatHex(b); }

    private static String digest(String algo, byte[] b) {
        try { return hex(MessageDigest.getInstance(algo).digest(b)); }
        catch (Exception e) { throw new IllegalArgumentException(e); }
    }

    private static String hmac(String algo, byte[] key, byte[] b) throws Exception {
        Mac mac = Mac.getInstance(algo);
        mac.init(new SecretKeySpec(key, algo));
        return hex(mac.doFinal(b));
    }

    private static DateTimeFormatter format(Object pattern) {
        return DateTimeFormatter.ofPattern((String) pattern, Locale.ENGLISH);
    }

    private static Temporal plus(String s, String amount) {
        Temporal t = s.length() == 10 ? LocalDate.parse(s) : OffsetDateTime.parse(s);
        TemporalAmount a = amount.contains("T") ? Duration.parse(amount) : Period.parse(amount);
        return t.plus(a);
    }

    private static List<List<String>> scan(String s, String re) {
        List<List<String>> out = new ArrayList<>();
        Matcher m = Pattern.compile(re).matcher(s);
        while (m.find()) {
            List<String> row = new ArrayList<>();
            for (int i = 0; i <= m.groupCount(); i++) row.add(m.group(i));
            out.add(row);
        }
        return out;
    }

    private static String changeCase(String how, String s) {
        List<String> words = Arrays.stream(s.replaceAll("([a-z0-9])([A-Z])", "$1 $2").split("[\\s_-]+"))
                .filter(w -> !w.isEmpty()).map(w -> w.toLowerCase(Locale.ROOT)).collect(Collectors.toList());
        String capital = words.stream().map(w -> Character.toUpperCase(w.charAt(0)) + w.substring(1)).collect(Collectors.joining(" "));
        return switch (how) {
            case "capitalize" -> capital;
            case "camelize" -> { String c = capital.replace(" ", ""); yield Character.toLowerCase(c.charAt(0)) + c.substring(1); }
            case "underscore" -> String.join("_", words);
            case "dasherize" -> String.join("-", words);
            default -> throw new IllegalArgumentException("dwCase inconnu : " + how);
        };
    }

    private static Object math(String f, double n) {
        double r = switch (f) {
            case "sin" -> Math.sin(n); case "cos" -> Math.cos(n); case "tan" -> Math.tan(n);
            case "asin" -> Math.asin(n); case "acos" -> Math.acos(n); case "atan" -> Math.atan(n);
            case "logn" -> Math.log(n); case "log10" -> Math.log10(n);
            case "toRadians" -> Math.toRadians(n); case "toDegrees" -> Math.toDegrees(n);
            default -> throw new IllegalArgumentException("dwMath inconnu : " + f);
        };
        return number(BigDecimal.valueOf(r));
    }
}
