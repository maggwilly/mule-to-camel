import com.dashjoin.jsonata.Jsonata;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.File;
import java.util.*;

/** Evaluates a list [{id, js, input}] and writes [{id, value} or {id, error}]. */
public class JsonataRunner {
    public static void main(String[] a) throws Exception {
        ObjectMapper json = new ObjectMapper();
        List<Object> out = new ArrayList<>();
        for (Object o : json.readValue(new File(a[0]), List.class)) {
            Map<?, ?> c = (Map<?, ?>) o;
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("id", c.get("id"));
            try {
                Jsonata e = Jsonata.jsonata((String) c.get("js"));
                Jsonata.Frame f = e.createFrame();
                new M2cFunctions().bindToFrame(f);
                Object v = e.evaluate(c.get("input"), f);
                r.put("value", json.readValue(json.writeValueAsString(v), Object.class));
            } catch (Throwable t) {
                r.put("error", String.valueOf(t.getMessage()));
            }
            out.add(r);
        }
        json.writeValue(new File(a[1]), out);
    }
}
