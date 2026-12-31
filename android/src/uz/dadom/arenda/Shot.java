package uz.dadom.arenda;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

/** Отдаёт камере один файл для снимка. Другие файлы приложения через него не открыть. */
public class Shot extends ContentProvider {
    static final Uri URI = Uri.parse("content://uz.dadom.arenda.shot/photo.jpg");

    static File file(Context c) {
        return new File(c.getCacheDir(), "photo.jpg");
    }

    @Override public boolean onCreate() { return true; }

    @Override public String getType(Uri uri) { return "image/jpeg"; }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!URI.getPath().equals(uri.getPath())) throw new FileNotFoundException();
        return ParcelFileDescriptor.open(file(getContext()), ParcelFileDescriptor.parseMode(mode));
    }

    @Override public Cursor query(Uri uri, String[] want, String where, String[] args, String order) {
        String[] columns = want != null ? want : new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(columns);
        MatrixCursor.RowBuilder row = c.newRow();
        for (String k : columns) {
            row.add(OpenableColumns.DISPLAY_NAME.equals(k) ? "photo.jpg"
                    : OpenableColumns.SIZE.equals(k) ? (Object) file(getContext()).length() : null);
        }
        return c;
    }

    @Override public Uri insert(Uri uri, ContentValues v) { throw new UnsupportedOperationException(); }

    @Override public int delete(Uri uri, String where, String[] args) { return 0; }

    @Override public int update(Uri uri, ContentValues v, String where, String[] args) { return 0; }
}
