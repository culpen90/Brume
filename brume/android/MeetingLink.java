package io.github.culpen90.brume;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class MeetingLink {
    private static final Pattern MEET = Pattern.compile(
            "(?:(?:https://)?meet\\.google\\.com/)?([a-z]{3}-[a-z]{4}-[a-z]{3})/?(?:[?#]\\S*)?",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern PAIR = Pattern.compile(
            "http://[a-z2-7]{56}\\.onion/#brume1\\.[A-Za-z0-9_-]{43}");
    private static final Pattern PREFIX = Pattern.compile(
            "(?:https?://)?meet\\.google\\.com(?:[/:?#]|$)", Pattern.CASE_INSENSITIVE);
    private static final Pattern SECRET = Pattern.compile("\\bbrume1\\.", Pattern.CASE_INSENSITIVE);

    static String code(String text) {
        Matcher match = MEET.matcher(text);
        return match.matches() ? match.group(1).toLowerCase(Locale.ROOT) : null;
    }

    static boolean isPair(String text) {
        return PAIR.matcher(text).matches();
    }

    static boolean containsKey(String text) {
        return SECRET.matcher(text).find();
    }

    static boolean recognizes(String text) {
        return code(text) != null || containsKey(text) || PREFIX.matcher(text).lookingAt();
    }
}
