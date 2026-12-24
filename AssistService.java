package org.venice.ffassist;

import android.app.*;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.Point;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.IBinder;
import android.view.WindowManager;

import java.nio.ByteBuffer;
import java.nio.IntBuffer;

public class AssistService extends Service {
    private MediaProjection mp;
    private VirtualDisplay vd;
    private ImageReader reader;

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent it, int flags, int id) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
            ? new Notification.Builder(this, chan())
            : new Notification.Builder(this);
        b.setContentTitle("FF Assist").setContentText("الالتقاط شغال")
         .setSmallIcon(android.R.drawable.ic_menu_view).setOngoing(true);

        if (Build.VERSION.SDK_INT >= 29)
            startForeground(7, b.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        else startForeground(7, b.build());

        if (mp == null) {
            MediaProjectionManager m =
                (MediaProjectionManager) getSystemService(MEDIA_PROJECTION_SERVICE);
            mp = m.getMediaProjection(it.getIntExtra("code", 0),
                                      it.getParcelableExtra("data"));
        }

        Point p = new Point();
        ((WindowManager) getSystemService(WINDOW_SERVICE)).getDefaultDisplay().getRealSize(p);
        Bus.sw = p.x; Bus.sh = p.y;
        Bus.w = Math.max(1, p.x / 3);
        Bus.h = Math.max(1, p.y / 3);

        reader = ImageReader.newInstance(Bus.w, Bus.h, 1, 2);
        vd = mp.createVirtualDisplay("cap", Bus.w, Bus.h,
                getResources().getDisplayMetrics().densityDpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                reader.getSurface(), null, null);

        reader.setOnImageAvailableListener(r -> grab(r), null);
        return START_STICKY;
    }

    private void grab(ImageReader r) {
        Image img = r.acquireLatestImage();
        if (img == null) return;
        try {
            Image.Plane pl = img.getPlanes()[0];
            ByteBuffer buf = pl.getBuffer();
            int stride = pl.getRowStride() / 4;
            int w = Bus.w, h = Bus.h;
            byte[] out = new byte[w * h * 3];
            int[] row = new int[stride];
            IntBuffer ib = buf.asIntBuffer();
            for (int y = 0; y < h; y++) {
                ib.position(y * stride);
                ib.get(row, 0, stride);
                for (int x = 0; x < w; x++) {
                    int px = row[x];
                    int o = (y * w + x) * 3;
                    out[o]     = (byte) (px & 0xff);
                    out[o + 1] = (byte) ((px >> 8) & 0xff);
                    out[o + 2] = (byte) ((px >> 16) & 0xff);
                }
            }
            Bus.pixels = out;
        } catch (Exception ignored) {
        } finally {
            img.close();
        }
    }

    private String chan() {
        NotificationChannel c = new NotificationChannel(
            "ff", "FF Assist", NotificationManager.IMPORTANCE_LOW);
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
            .createNotificationChannel(c);
        return "ff";
    }

    @Override public void onDestroy() {
        try { if (vd != null) vd.release(); } catch (Exception ignored) {}
        try { if (mp != null) mp.stop(); } catch (Exception ignored) {}
        Bus.pixels = null;
        super.onDestroy();
    }
}