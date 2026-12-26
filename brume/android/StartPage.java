package io.github.culpen90.brume;

import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.graphics.Matrix;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.util.TypedValue;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.TextView;
import java.util.function.Consumer;

public final class StartPage extends FrameLayout {
    private final Consumer<String> navigate;
    private final EditText query;
    private final float density;
    private AlertDialog about;
    private AlertDialog meeting;
    private boolean opening;

    public StartPage(Context context, Consumer<String> navigate) {
        super(context);
        this.navigate = navigate;
        density = getResources().getDisplayMetrics().density;
        inflate(context, R.layout.brume_home, this);
        query = findViewById(R.id.brume_query);
        query.setOnEditorActionListener((field, action, event) -> {
            if (action == EditorInfo.IME_ACTION_SEARCH ||
                    (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER &&
                            event.getAction() == KeyEvent.ACTION_DOWN)) {
                search();
                return true;
            }
            return false;
        });
        findViewById(R.id.brume_submit).setOnClickListener(view -> search());
        findViewById(R.id.brume_check).setOnClickListener(view -> open("https://check.torproject.org/"));
        findViewById(R.id.brume_info).setOnClickListener(view -> showAbout());
        findViewById(R.id.brume_meeting).setOnClickListener(view -> showMeeting(""));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        opening = false;
    }

    private void search() {
        String text = query.getText().toString().trim();
        if (text.isEmpty()) {
            query.requestFocus();
            getContext().getSystemService(InputMethodManager.class).showSoftInput(query, 0);
            return;
        }
        if (MeetingLink.recognizes(text)) {
            query.setText("");
            showMeeting(text);
            return;
        }
        open(Uri.parse("https://www.bing.com/search").buildUpon()
                .appendQueryParameter("q", text).build().toString());
    }

    private void open(String url) {
        if (opening || !isAttachedToWindow()) {
            return;
        }
        opening = true;
        query.setText("");
        query.clearFocus();
        getContext().getSystemService(InputMethodManager.class)
                .hideSoftInputFromWindow(getWindowToken(), 0);
        navigate.accept(url);
    }

    private void showAbout() {
        about = new AlertDialog.Builder(getContext(), android.R.style.Theme_Material_Dialog_Alert)
                .setIcon(R.drawable.brume_mark)
                .setTitle(R.string.brume_title)
                .setMessage(R.string.brume_notice)
                .setPositiveButton(android.R.string.ok, null)
                .setNeutralButton(R.string.brume_updates, (dialog, which) ->
                        open("https://github.com/culpen90/Brume/releases"))
                .show();
        style(about);
    }

    private void showMeeting(String text) {
        View content = inflate(getContext(), R.layout.brume_meeting, null);
        EditText code = content.findViewById(R.id.brume_meeting_code);
        EditText pair = content.findViewById(R.id.brume_meeting_pair);
        String prefilled = MeetingLink.code(text);
        (MeetingLink.containsKey(text) ? pair : code).setText(prefilled == null ? text : prefilled);
        meeting = new AlertDialog.Builder(getContext(), android.R.style.Theme_Material_Dialog_Alert)
                .setTitle(R.string.brume_meeting)
                .setView(content)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.brume_meeting_enter, null)
                .setOnDismissListener(dialog -> {
                    code.setText("");
                    pair.setText("");
                    meeting = null;
                })
                .create();
        meeting.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        meeting.show();
        style(meeting);
        meeting.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(view -> {
            String id = MeetingLink.code(code.getText().toString().trim());
            String link = pair.getText().toString().trim();
            if (id == null) {
                code.requestFocus();
                code.setError(getContext().getString(R.string.brume_meeting_invalid));
            } else if (!MeetingLink.isPair(link)) {
                pair.requestFocus();
                pair.setError(getContext().getString(R.string.brume_pair_invalid));
            } else {
                meeting.dismiss();
                open(link + "." + id);
            }
        });
        (code.length() > 0 ? pair : code).requestFocus();
    }

    private static void style(AlertDialog dialog) {
        dialog.getWindow().setBackgroundDrawableResource(R.drawable.brume_dialog);
        for (int action : new int[]{DialogInterface.BUTTON_POSITIVE, DialogInterface.BUTTON_NEGATIVE,
                DialogInterface.BUTTON_NEUTRAL}) {
            Button button = dialog.getButton(action);
            button.setTextColor(0xFF8DEBCF);
            button.setAllCaps(false);
        }
    }

    @Override
    protected void onDetachedFromWindow() {
        if (meeting != null) {
            meeting.dismiss();
            meeting = null;
        }
        if (about != null) {
            about.dismiss();
            about = null;
        }
        super.onDetachedFromWindow();
    }

    @Override
    protected void onMeasure(int widthSpec, int heightSpec) {
        int width = MeasureSpec.getSize(widthSpec);
        int height = MeasureSpec.getSize(heightSpec);
        boolean compact = height < 540 * density;
        boolean tiny = height < 235 * density;
        TextView brand = findViewById(R.id.brume_brand);
        TextView note = findViewById(R.id.brume_note);
        View form = findViewById(R.id.brume_form);
        boolean editing = query.hasFocus() && height < 180 * density;
        findViewById(R.id.brume_header).setVisibility(editing ? GONE : VISIBLE);
        findViewById(R.id.brume_meeting).setVisibility(editing ? GONE : VISIBLE);
        brand.setVisibility(tiny ? GONE : VISIBLE);
        brand.setTextSize(TypedValue.COMPLEX_UNIT_SP, compact ? 34 : 46);
        Drawable mark = brand.getCompoundDrawablesRelative()[0];
        int size = Math.round((compact ? 38 : 52) * density);
        if (mark.getBounds().width() != size) {
            mark.setBounds(0, 0, size, size);
            brand.setCompoundDrawablesRelative(mark, null, null, null);
        }
        note.setBackgroundResource(compact ? R.drawable.brume_caption : 0);
        MarginLayoutParams params = (MarginLayoutParams) form.getLayoutParams();
        params.width = width > 592 * density ? Math.round(552 * density) : ViewGroup.LayoutParams.MATCH_PARENT;
        params.topMargin = Math.round((compact ? 12 : 24) * density);
        super.onMeasure(widthSpec, heightSpec);
    }

    @Override
    protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
        super.onSizeChanged(width, height, oldWidth, oldHeight);
        ImageView coast = findViewById(R.id.brume_coast);
        float w = coast.getDrawable().getIntrinsicWidth();
        float h = coast.getDrawable().getIntrinsicHeight();
        float scale = Math.max(width / w, height / h);
        float vertical = Math.min(scale, 1.15f * height / h);
        Matrix matrix = new Matrix();
        matrix.setScale(scale, vertical);
        matrix.postTranslate((width - w * scale) * 0.84f, (height - h * vertical) * 0.55f);
        coast.setImageMatrix(matrix);
    }
}
