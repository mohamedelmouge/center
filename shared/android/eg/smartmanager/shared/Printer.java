package eg.smartmanager.shared;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.Charset;

/**
 * Sends a PDF to a printer on the same network as the phone.
 *
 * The server cannot do this: a center's printer lives at 192.168.x.x, which is
 * not reachable from a hosted server. The phone is on that network, so it takes
 * the file the server drew and puts it on the wire here.
 *
 * Two protocols, because the printers centers buy fall in two groups: IPP on
 * port 631 (modern network printers, what AirPrint speaks) and the raw
 * JetDirect stream on port 9100 (cheaper network printers and print servers).
 */
public final class Printer {

    private static final int TIMEOUT_MS = 8000;

    private Printer() {
    }

    /** Sends the document. Returns null on success, or a reason a person can read. */
    public static String send(String host, int port, String protocol, String path, String title, byte[] document) {
        if (host == null || host.length() == 0) {
            return "العنوان فاضي";
        }
        if (document == null || document.length == 0) {
            return "مفيش مستند";
        }
        try {
            if ("raw".equalsIgnoreCase(protocol)) {
                raw(host, port, document);
            } else {
                ipp(host, port, path == null || path.length() == 0 ? "/ipp/print" : path, title, document);
            }
            return null;
        } catch (IOException problem) {
            return "مش قادر أوصل للطابعة " + host + ":" + port + " (" + problem.getMessage() + ")";
        } catch (RuntimeException problem) {
            return "خطأ في الطبع: " + problem.getMessage();
        }
    }

    private static void raw(String host, int port, byte[] document) throws IOException {
        Socket socket = connect(host, port);
        try {
            OutputStream out = socket.getOutputStream();
            out.write(document);
            out.flush();
        } finally {
            socket.close();
        }
    }

    private static void ipp(String host, int port, String path, String title, byte[] document) throws IOException {
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        attribute(body, 0x47, "attributes-charset", "utf-8");
        attribute(body, 0x48, "attributes-natural-language", "ar");
        attribute(body, 0x45, "printer-uri", "ipp://" + host + ":" + port + path);
        attribute(body, 0x42, "requesting-user-name", "center");
        attribute(body, 0x42, "job-name", title == null ? "center" : title);
        attribute(body, 0x49, "document-format", "application/pdf");

        ByteArrayOutputStream payload = new ByteArrayOutputStream();
        payload.write(new byte[]{0x01, 0x01, 0x00, 0x02, 0x00, 0x00, 0x00, 0x01});   // 1.1, Print-Job
        payload.write(0x01);                                                          // operation attributes
        payload.write(body.toByteArray());
        payload.write(0x03);                                                          // end of attributes
        payload.write(document);

        Socket socket = connect(host, port);
        try {
            byte[] bytes = payload.toByteArray();
            String head = "POST " + path + " HTTP/1.1\r\nHost: " + host + ":" + port
                    + "\r\nContent-Type: application/ipp\r\nContent-Length: " + bytes.length
                    + "\r\nConnection: close\r\n\r\n";
            OutputStream out = socket.getOutputStream();
            out.write(head.getBytes(Charset.forName("US-ASCII")));
            out.write(bytes);
            out.flush();
            byte[] reply = read(socket.getInputStream());
            if (reply.length >= 4) {
                int status = ((reply[2] & 0xff) << 8) | (reply[3] & 0xff);
                if (status >= 0x0400) {
                    throw new IOException("الطابعة رفضت المستند (كود " + Integer.toHexString(status) + ")");
                }
            }
        } finally {
            socket.close();
        }
    }

    private static Socket connect(String host, int port) throws IOException {
        Socket socket = new Socket();
        socket.connect(new InetSocketAddress(host, port), TIMEOUT_MS);
        socket.setSoTimeout(TIMEOUT_MS);
        return socket;
    }

    private static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] chunk = new byte[4096];
        int read;
        while ((read = in.read(chunk)) > 0) {
            buffer.write(chunk, 0, read);
            if (buffer.size() > 1 << 20) {
                break;
            }
        }
        return buffer.toByteArray();
    }

    private static void attribute(ByteArrayOutputStream out, int tag, String name, String value) throws IOException {
        byte[] nameBytes = name.getBytes(Charset.forName("UTF-8"));
        byte[] valueBytes = value.getBytes(Charset.forName("UTF-8"));
        out.write(tag);
        out.write((nameBytes.length >> 8) & 0xff);
        out.write(nameBytes.length & 0xff);
        out.write(nameBytes);
        out.write((valueBytes.length >> 8) & 0xff);
        out.write(valueBytes.length & 0xff);
        out.write(valueBytes);
    }
}
