# Saltbound • coordinates in cm, Blender -Y forward, +X character left
def joints():
    bones={}
    def add(name,head,tail,parent=None):
        bones[name]=(head,tail,parent)
    add("root",(0,0,0),(0,-15,0))
    add("pelvis",(0,0,103),(0,0,117),"root")
    add("spine_01",(0,0,117),(0,0,135),"pelvis")
    add("spine_02",(0,0,135),(0,0,151),"spine_01")
    add("spine_03",(0,0,151),(0,0,172),"spine_02")
    add("neck_01",(0,0,172),(0,-3,185),"spine_03")
    add("head",(0,-3,185),(0,-4,202),"neck_01")
    add("jaw",(0,-6,187),(0,-14,180),"head")
    for s,d in [('l',1),('r',-1)]:
        def arm(n,h,t,p):add(n+'_'+s,h,t,p+'_'+s if p!='spine_03' else p)
        hip=(d*10.8,0,103);knee=(d*15.1,-2.7,58);ankle=(d*19.6,0,12)
        ball=(d*21.8,-13,4.2)
        bones['thigh_'+s]=(hip,knee,'pelvis')
        arm('calf',knee,ankle,'thigh')
        arm('foot',ankle,ball,'calf')
        arm('ball',ball,(d*22.5,-20,3),'foot')
        shoulder=(d*(21.7 if d>0 else 22.2),0,163)
        elbow=(31.9,2,137) if d>0 else (-34.6,2,139)
        wrist=(44.6,-2,114) if d>0 else (-44,-3,113.8)
        palm=(47,-3.5,102.5) if d>0 else (-42,-6,100)
        arm('clavicle',(d*4,0,166),shoulder,'spine_03')
        arm('upperarm',shoulder,elbow,'clavicle')
        arm('lowerarm',elbow,wrist,'upperarm')
        arm('hand',wrist,palm,'lowerarm')
    for n,(a,b,c) in enumerate([
        ((-36,-6,103),(-33,-7,94),(-35,-10,76)),
        ((-43,-9,101),(-43,-10,92),(-37,-15,67.8)),
        ((-49,-4,101),(-50,-5,90),(-43,-10,67.5))]):
        add('claw_%d_r'%(n+1),a,b,'hand_r')
        add('talon_%d_r'%(n+1),b,c,'claw_%d_r'%(n+1))
    for n,(a,b,c) in enumerate([
        ((43,-4,109),(39,-7,103),(36,-8,96)),
        ((45,-6,102),(44.7,-7,95),(41.3,-9,89)),
        ((48.3,-4,102),(49,-5,94),(44,-9,85.3)),
        ((49,-1,102),(49.5,-1,94),(46,-6,87)),
        ((49,1.1,103),(49,1.4,96),(46,-3,90))]):
        name=['thumb','index','middle','ring','pinky'][n]
        add(name+'_01_l',a,b,'hand_l')
        add(name+'_02_l',b,c,name+'_01_l')
    return bones
def build():
    import bpy
    bpy.ops.object.armature_add(enter_editmode=True)
    arm=bpy.context.object
    arm.name='Armature';arm.data.name='Saltbound'
    bs=arm.data.edit_bones
    bs.remove(bs[0])
    for name,(h,t,p) in joints().items():
        b=bs.new(name);b.head=h;b.tail=t;b.roll=0
        if p:b.parent=bs[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.show_in_front=True
    arm.data.display_type='STICK'
    return arm
