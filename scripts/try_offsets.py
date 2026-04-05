import marshal, sys
p='recovered_pyc/cw_main_screen.pyc'
b=open(p,'rb').read()
for off in (0,4,8,12,16,20,24,28,32,48,64):
    try:
        co=marshal.loads(b[off:])
        print('OK at offset',off,'type',type(co),'name',getattr(co,'co_name',None),'consts',len(co.co_consts))
        break
    except Exception as e:
        print('fail at',off, type(e).__name__, e)
