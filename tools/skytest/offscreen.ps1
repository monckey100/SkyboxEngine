param($procId)
Add-Type @"
using System;using System.Runtime.InteropServices;
public class W{[StructLayout(LayoutKind.Sequential)]public struct P{public int len,flags,show,mx,my,xx,xy,l,t,r,b;}
[DllImport("user32.dll")]public static extern bool GetWindowPlacement(IntPtr h,ref P p);[DllImport("user32.dll")]public static extern bool SetWindowPlacement(IntPtr h,ref P p);
public static void Go(IntPtr h){P p=new P();p.len=Marshal.SizeOf(typeof(P));GetWindowPlacement(h,ref p);int w=p.r-p.l,q=p.b-p.t;p.l=-9000;p.t=0;p.r=p.l+w;p.b=q;p.show=4;SetWindowPlacement(h,ref p);}}
"@
[W]::Go((Get-Process -Id $procId).MainWindowHandle)
