param($procId,$out)
Add-Type -ReferencedAssemblies System.Drawing @"
using System;using System.Runtime.InteropServices;using System.Drawing;
public class G{[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr d,uint f);[DllImport("user32.dll")]public static extern bool GetClientRect(IntPtr h,out R r);public struct R{public int l,t,r,b;}
public static void Go(IntPtr h,string o){R r;GetClientRect(h,out r);var b=new Bitmap(r.r,r.b);var g=Graphics.FromImage(b);var d=g.GetHdc();PrintWindow(h,d,3);g.ReleaseHdc(d);b.Save(o);Console.WriteLine(r.r+"x"+r.b);}}
"@
[G]::Go((Get-Process -Id $procId).MainWindowHandle,$out)
