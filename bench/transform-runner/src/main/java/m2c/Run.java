package m2c;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.apache.camel.Exchange;
import org.apache.camel.ProducerTemplate;
import org.apache.camel.component.jsonata.JsonataFrameBinding;
import org.apache.camel.impl.DefaultCamelContext;

/** Sends each case [{id, steps: [endpoint URI], input: text}] through its Camel steps and writes [{id, value} or {id, error, step}]. */
public class Run {
    public static void main(String[] a) throws Exception {
        ObjectMapper json = new ObjectMapper();
        List<Object> out = new ArrayList<>();
        try (DefaultCamelContext camel = new DefaultCamelContext()) {
            JsonataFrameBinding dw = frame -> new M2cFunctions().bindToFrame(frame);
            camel.getRegistry().bind("dw", JsonataFrameBinding.class, dw);
            camel.start();
            ProducerTemplate send = camel.createProducerTemplate();
            for (Object o : json.readValue(new File(a[0]), List.class)) {
                Map<?, ?> c = (Map<?, ?>) o;
                Map<String, Object> r = new LinkedHashMap<>();
                r.put("id", c.get("id"));
                Object body = c.get("input");
                for (Object step : (List<?>) c.get("steps")) {
                    Object in = body;
                    Exchange e = send.request((String) step, x -> x.getMessage().setBody(in));
                    if (e.getException() != null) {
                        Throwable t = e.getException();
                        while (t.getCause() != null) t = t.getCause();
                        r.put("error", String.valueOf(t.getMessage()));
                        r.put("step", step);
                        break;
                    }
                    body = e.getMessage().getBody();
                }
                if (!r.containsKey("error")) r.put("value", camel.getTypeConverter().convertTo(String.class, body));
                out.add(r);
            }
        }
        json.writeValue(new File(a[1]), out);
    }
}
