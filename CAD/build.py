"""Parametric FreeCAD 1.0 models.

Open the FCStd and edit 00 | Parameters. Lengths, tooth counts, angles and
thread sections are expressions, so the bodies and the drawing recompute.
A new roller or a new thread start is a copy of that body.

Rebuild, from any directory, with FreeCAD's console Python:

    freecadcmd path\\to\\CAD\\build.py path\\to\\empty_output_folder

Defaults come from parameters.py when that module imports.
"""
from pathlib import Path
from math import sin, cos, radians, sqrt
import sys, os, json, time
import FreeCAD as App
import Part, Sketcher, TechDraw
sys.path.append(str(Path(App.getHomePath()) / 'Mod/PartDesign'))
import InvoluteGearFeature as gears

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import parameters as CATALOG
except Exception:
    CATALOG = None

def catalog(path, fallback):
    if CATALOG is None:
        return fallback
    obj = CATALOG.model
    try:
        for part in path.split('.'):
            obj = getattr(obj, part)
    except Exception:
        return fallback
    return obj

V = App.Vector
Z, X, Y = V(0,0,1), V(1,0,0), V(0,1,0)
directory = Path(sys.argv[1]).resolve()
directory.mkdir(exist_ok=True, parents=True)
navy, alloy, bronze, dark, green, gold, ice, red = (
    '30475D','B5C6CF','C97843','526579','258E87','E6AF4B','63B7D1','D9564C')
jobs = {}

def assembly(name, title):
    def register(fn):
        jobs[name]=(title,fn)
        return fn
    return register

def section(name):
    global group
    group=doc.addObject('App::DocumentObjectGroup','Module')
    group.Label=name

def dim(key,value,description):
    params.addProperty('App::PropertyLength',key,'Dimensions',description)
    setattr(params,key,value)
    return 'Parameters.'+key

def integer(key,value,description):
    params.addProperty('App::PropertyInteger',key,'Dimensions',description)
    setattr(params,key,int(value))
    return 'Parameters.'+key

def scalar(key,value,description):
    params.addProperty('App::PropertyFloat',key,'Dimensions',description)
    setattr(params,key,float(value))
    return 'Parameters.'+key

def angle_dim(key,value,description):
    params.addProperty('App::PropertyAngle',key,'Dimensions',description)
    setattr(params,key,value)
    return 'Parameters.'+key

def formula(key,expression,description,kind='App::PropertyLength'):
    params.addProperty(kind,key,'Dimensions',description)
    setattr(params,key,0)
    params.setExpression(key,expression)
    return 'Parameters.'+key

def drive(obj,key,value):
    if isinstance(value,str):
        obj.setExpression(key,value)
    else:
        setattr(obj,key,value)

def node(kind,label):
    obj=doc.addObject(kind,kind.split('::')[-1])
    obj.Label=label
    return obj

def place(obj,xyz,axis=Z,turn=0):
    turn_n=0 if isinstance(turn,str) else turn
    rot=App.Rotation(Z,axis).multiply(App.Rotation(Z,turn_n))
    obj.Placement=App.Placement(V(*[0 if isinstance(n,str) else n for n in xyz]),rot)
    for letter,n in zip('xyz',xyz):
        if isinstance(n,str):
            obj.setExpression('Placement.Base.'+letter,n)
    if isinstance(turn,str):
        obj.setExpression('Placement.Rotation.Angle',turn)
    return obj

def show(obj,color):
    group.addObject(obj)
    obj.Visibility=True
    colors[obj.Name]=color
    parts.append(obj)
    return obj

def raw_cyl(label,r,h,pos,axis=Z,arc=360,turn=0):
    obj=node('Part::Cylinder',label)
    drive(obj,'Radius',r)
    drive(obj,'Height',h)
    drive(obj,'Angle',arc)
    return place(obj,pos,axis,turn)

def cyl(label,r,h,x,y,z,color=alloy,axis=Z,arc=360,turn=0):
    return show(raw_cyl(label,r,h,(x,y,z),axis,arc,turn),color)

def box(label,x,y,z,l,w,h,color=alloy,angle=0):
    obj=node('Part::Box',label)
    for k,n in zip(('Length','Width','Height'),(l,w,h)):
        drive(obj,k,n)
    place(obj,(x,y,z),Z,angle)
    return show(obj,color)

def cut(label,base,tool):
    obj=node('Part::Cut',label)
    obj.Base=base
    obj.Tool=tool
    base.Visibility=tool.Visibility=False
    return obj

def ring(label,r,inside,h,x,y,z,color=alloy,axis=Z,holes=(),arc=360,turn=0):
    outer=raw_cyl(label+' blank',r,h,(0,0,0),arc=arc,turn=turn)
    body=outer
    for i,(dx,dy,rad) in enumerate(([(0,0,inside)] if inside else [])+list(holes)):
        tool=raw_cyl(label+' bore '+str(i+1),rad,1,(dx,dy,-1))
        tool.setExpression('Height',outer.Name+'.Height + 2 mm')
        body=cut(label+' cut '+str(i+1),body,tool)
    body.Label=label
    place(body,(x,y,z),axis)
    return show(body,color)

def circle(n,r,offset=0):
    for i in range(n):
        angle=offset+360*i/n
        yield r*cos(radians(angle)),r*sin(radians(angle)),angle

def bolt(n,r,rad,offset=0):
    return [(x,y,rad) for x,y,a in circle(n,r,offset)]

def bolt_x(n,r,rad,offset=0):
    """Bolt circle whose pitch radius and hole radius are expressions."""
    out=[]
    for i in range(n):
        a=f'{offset+360*i/n:.6f} deg'
        out.append((f'({r}) * cos({a})',f'({r}) * sin({a})',rad))
    return out

def P(name):
    return 'Parameters.'+name

def extrude(label,profile,h):
    body=node('Part::Extrusion',label)
    body.Base=profile
    body.DirMode='Custom'
    body.Dir=Z
    body.Solid=True
    drive(body,'LengthFwd',h)
    profile.Visibility=False
    return body

def gear(label,teeth,module,h,bore,x,y,z,color,angle=0,internal=False,stub=False,
         pressure=None,addendum=None,dedendum=None,fillet=None,shift=None,quiet=False):
    g=gears.makeInvoluteGear('Involute')
    g.Label=label+' tooth form'
    g.ExternalGear=not internal
    g.HighPrecision=False
    if addendum is None:
        addendum=.8 if stub else (.7 if internal else 1)
    if stub and pressure is None:
        pressure=30
    if stub and dedendum is None:
        dedendum=1
    if stub and fillet is None:
        fillet=.18
    drive(g,'NumberOfTeeth',teeth)
    drive(g,'Modules',module)
    if pressure is not None:
        drive(g,'PressureAngle',pressure)
    drive(g,'AddendumCoefficient',addendum)
    if dedendum is not None:
        drive(g,'DedendumCoefficient',dedendum)
    if fillet is not None:
        drive(g,'RootFilletCoefficient',fillet)
    if shift is not None:
        drive(g,'ProfileShiftCoefficient',shift)
    e=extrude(label+' teeth',g,h)
    blank=raw_cyl(label+' diameter',bore,h,(0,0,0))
    result=cut(label,blank,e) if internal else cut(label,e,blank)
    placed=place(result,(x,y,z),Z,angle)
    if quiet:
        placed.Visibility=False
        return placed
    return show(placed,color)

def wedge(label):
    """A pie centered on +X. SectorAngle and WedgeRadius follow the parameters."""
    body=raw_cyl(label,'Parameters.WedgeRadius','Parameters.FaceWidth + 2 mm',(0,0,'-1 mm'),Z,
                 'Parameters.SectorAngle','-Parameters.SectorAngle / 2')
    body.Visibility=False
    return body

def intersect(label,base,tool,color,z=0):
    obj=node('Part::Common',label)
    obj.Base=base
    obj.Tool=tool
    base.Visibility=tool.Visibility=False
    return show(place(obj,(0,0,z)),color)

def elliptic(label,a,b,h,z,bore,color):
    profile=node('Part::Ellipse',label+' ellipse')
    drive(profile,'MajorRadius',a)
    drive(profile,'MinorRadius',b)
    e=extrude(label+' blank',profile,h)
    if isinstance(bore,tuple):
        inner=node('Part::Ellipse',label+' internal ellipse')
        drive(inner,'MajorRadius',bore[0])
        drive(inner,'MinorRadius',bore[1])
        tool=extrude(label+' clearance',inner,h)
    else:
        tool=raw_cyl(label+' clearance',bore,h,(0,0,0))
    return show(place(cut(label,e,tool),(0,0,z)),color)

def helix(label,r,pitch,height,x,y,z,phase=0,axis=Z):
    obj=node('Part::Helix',label)
    drive(obj,'Radius',r)
    drive(obj,'Pitch',pitch)
    drive(obj,'Height',height)
    place(obj,(x,y,z),axis,phase)
    return show(obj,bronze)

def stash(obj):
    group.addObject(obj)
    obj.Visibility=False
    return obj

def thread_rib(label,pitch_radius,radius_value,lead,pitch,pitch_value,truncation,trunc_value,length,z,phase,color,internal=False,x=0,y=0):
    """One solid start. The section sketch and the helix are both expression-driven."""
    path=node('Part::Helix',label+' helix')
    drive(path,'Radius',pitch_radius)
    drive(path,'Pitch',lead)
    drive(path,'Height',length)
    stash(path)
    profile=node('Sketcher::SketchObject',label+' section')
    profile.Placement=App.Placement(V(0,0,0),App.Rotation(X,90))
    depth=pitch_value*(1-trunc_value)/4
    half=pitch_value*trunc_value/4
    root_y=pitch_value/2-half
    if internal:
        crest_r,root_r=radius_value-depth,radius_value+depth
        crest_expr=pitch_radius+' - '+pitch+' * (1 - '+truncation+') / 4'
        root_expr=pitch_radius+' + '+pitch+' * (1 - '+truncation+') / 4'
    else:
        crest_r,root_r=radius_value+depth,radius_value-depth
        crest_expr=pitch_radius+' + '+pitch+' * (1 - '+truncation+') / 4'
        root_expr=pitch_radius+' - '+pitch+' * (1 - '+truncation+') / 4'
    pts=[(crest_r,-half),(crest_r,half),(root_r,root_y),(root_r,-root_y)]
    for i,(px,py) in enumerate(pts):
        nxt=pts[(i+1)%4]
        profile.addGeometry(Part.LineSegment(V(px,py,0),V(nxt[0],nxt[1],0)),False)
    for i in range(4):
        profile.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%4,1))
    half_expr=pitch+' * '+truncation+' / 4'
    root_expr_y=pitch+' / 2 - '+half_expr
    specs=[
        ('CrestX','DistanceX',0,crest_r,crest_expr),
        ('CrestY','DistanceY',0,-half,'-('+half_expr+')'),
        ('CrestX2','DistanceX',1,crest_r,crest_expr),
        ('CrestY2','DistanceY',1,half,half_expr),
        ('RootX','DistanceX',2,root_r,root_expr),
        ('RootY','DistanceY',2,root_y,root_expr_y),
        ('RootX2','DistanceX',3,root_r,root_expr),
        ('RootY2','DistanceY',3,-root_y,'-('+root_expr_y+')'),
    ]
    for name,kind,geo,seed,expr in specs:
        index=profile.addConstraint(Sketcher.Constraint(kind,geo,1,seed))
        profile.renameConstraint(index,name)
        profile.setExpression('Constraints.'+name,expr)
    stash(profile)
    sweep=node('Part::Sweep',label)
    sweep.Sections=[profile]
    sweep.Spine=(path,[])
    sweep.Solid=True
    sweep.Frenet=True
    place(sweep,(x,y,z),Z,phase)
    return show(sweep,color)

def make_sheet(code,title,items,index):
    page=node('TechDraw::DrawPage','A3 | '+title)
    tpl=node('TechDraw::DrawSVGTemplate','Edit title block')
    tpl.Template=App.getResourceDir()+'Mod/TechDraw/Templates/A3_Landscape_TD.svg'
    page.Template=tpl
    texts=tpl.EditableTexts
    texts.update({'AuthorName':'Robotics R&D','CheckDate':'-','CreationDate':'15 Dec 2026',
                  'DrawingNumber':code[:2]+'-R1-'+str(index),'FC-Title':title,
                  'SheetNumber':str(index),'Subtitle':'Concept / mm','SupervisorName':'Review pending',
                  'Weight':'TBD','scale':'As shown'})
    tpl.EditableTexts=texts
    bounds=App.BoundBox()
    for obj in items:
        bounds.add(obj.Shape.BoundBox)
    size=max(bounds.XLength,bounds.YLength,bounds.ZLength)
    scale=max(s for s in [.025,.05,.08,.1,.125,.15,.2,.25,.33,.4,.5,.67,1,1.5,2,2.5,3,4,5,6,8,10] if size*s<=147)
    for title2,direction,xdirection,x in [('Plan',Z,X,108),('Elevation',-Y,X,308)]:
        view=node('TechDraw::DrawViewPart',title2+' | '+title)
        view.Source=items
        view.Direction=direction
        view.XDirection=xdirection
        view.ScaleType='Custom'
        view.Scale=scale
        view.CoarseView=True
        page.addView(view)
        view.X=x
        view.Y=178
        view.Visibility=True
    note=node('TechDraw::DrawViewAnnotation','Drawing notes')
    note.Text=[title+'   /   R1','PLAN     +Z                          ELEVATION     -Y',
               'Scale '+str(scale)+' : 1     /     millimetres',
               'Edit 00 | Parameters. Bodies and this sheet recompute.',
               'A copied body is how a roller or a thread start is added.']
    note.TextSize=3.2
    page.addView(note)
    note.X=104
    note.Y=48
    if index==1:
        add_schedule(page)
    page.Visibility=False
    return page

def add_schedule(page):
    props=[p for p in params.PropertiesList if params.getGroupOfProperty(p)=='Dimensions']
    if not props:
        return
    try:
        table=node('Spreadsheet::Sheet','Schedule')
        table.Label='01  |  Drawing values'
        table.set('A1','Parameter')
        table.set('B1','Value')
        for row,prop in enumerate(props,2):
            table.set('A'+str(row),prop)
            table.set('B'+str(row),'=Parameters.'+prop)
        view=node('TechDraw::DrawViewSpreadsheet','Parameter schedule')
        view.Source=table
        view.CellStart='A1'
        view.CellEnd='B'+str(1+len(props))
        page.addView(view)
        view.X=250
        view.Y=48
        view.Scale=.45
        table.Visibility=False
    except Exception as exc:
        print('schedule skipped',exc)

def sheet(label,*objects):
    details.append((label,list(objects)))

def make(code,title,fn):
    global doc, params, parts, colors, details
    path=directory/(code+'.FCStd')
    if path.exists():
        raise FileExistsError(path)
    doc=App.newDocument('Design'+code[:2])
    doc.Label=title
    params=doc.addObject('App::VarSet','Parameters')
    params.Label='00  |  Parameters'
    parts,colors,details=[],{},[]
    fn()
    doc.recompute()
    for o in doc.Objects:
        if 'Invalid' in o.State:
            raise ValueError((o.Label,o.State))
    for obj in parts:
        if obj.Shape.isNull() or (obj.TypeId!='Part::Helix' and not obj.Shape.Solids):
            raise ValueError('Missing body '+obj.Label)
    visible=[o for o in parts if o.TypeId!='Part::Helix']
    make_sheet(code,title,visible,1)
    for i,(label,objs) in enumerate(details,2):
        make_sheet(code,label,objs,i)
    doc.recompute()
    doc.saveAs(str(path))
    (directory/(code+'.json')).write_text(json.dumps(colors))
    print(code,len(visible),'solid components',1+len(details),'sheets',flush=True)
    App.closeDocument(doc.Name)

def electronics(z):
    section('Edge control and sensing')
    pcb=ring('Controller PCB',39,9,1.6,0,0,z,green,holes=bolt(4,34,1.6,45))
    box('Control MCU and inference accelerator',-7,13,z+1.6,14,14,1.5,dark)
    box('CAN FD transceiver',-5,-25,z+1.6,10,6,1.4,dark)
    box('Power and data header',-8,-35,z+1.6,16,7,5,gold)
    for x in [-28,20]:
        for y in [-13,-3,7]:
            box('Power switch',x,y,z+1.6,8,6,1.4,navy)
    for x,y,a in circle(4,34,45):
        ring('Threaded spacer',2.5,1.6,3,x,y,z-3,gold)
    ring('Absolute encoder track',8,3,1,0,0,z,bronze)
    box('Encoder read head',-2,-2,z+1,4,4,1,dark)
    sheet('Edge controller board',pcb)

def cooling(z):
    section('Replaceable thermal cartridge')
    rim=dim('FinRadius',54,'Outer fin radius. Keep above the sleeve radius.')
    ring('Stator contact sleeve',46,43,24,0,0,z,navy)
    for i in range(6):
        ring('Annular cooling fin',rim,46,1.25,0,0,z+1+i*4,ice)
    for a in (0,120,240):
        ring('Insulating thermal shoe',42,24,1,0,0,z+24,green,arc=114,turn=a+3)
    plate=ring('Heat spreader',46,10,2,0,0,z+25,alloy,holes=bolt(4,34,1.6,45))
    sheet('Rear thermal spreader',plate)

def motor():
    section('Radial flux motor')
    ring('Hollow motor shaft',7,3,30,0,0,-29,alloy)
    ring('Rotor back iron',22,7,22,0,0,-26,dark)
    for x,y,a in circle(14,22):
        ring('Magnet segment',24,22,22,0,0,-26,red if a<1 else bronze,arc=23,turn=a)
    ring('Stator yoke',43,38,24,0,0,-27,alloy)
    for x,y,a in circle(12,33):
        ring('Wound sector',38,26,22,0,0,-26,bronze,arc=23,turn=a+3.5)
        ring('Tooth tip',26,24.6,22,0,0,-26,dark,arc=28,turn=a+1)
    cooling(-27)
    electronics(-35)
    section('Rear retention')
    ring('Controller rim',46,40,11,0,0,-38,navy)
    ring('Rear shield',46,4,2,0,0,-40,dark,holes=bolt(6,43,1.5))
    ring('Shaft bearing',10,7,3,0,0,-3,alloy)

@assembly('01_Quadruped_Q6','Leg joint 6 to 1')
def leg():
    motor()
    section('Fixed ring and planetary stage')
    m=dim('GearModule',.8,'Common module. Recheck wall, bolt land and pin layout when changing.')
    face=dim('FaceWidth',10,'Gear face width')
    ring('Motor side bearing plate',46,10,1,0,0,0,navy)
    ring('Input coupler',10,4,1,0,0,0,gold)
    gear('Sun 18T',18,m,face,3,0,0,1,bronze)
    gear('Fixed internal ring 90T',90,m,face,43,0,0,1,dark,2,True)
    ring('Ring locating shell',46,43,face,0,0,1,navy)
    holes=[]
    for x,y,a in circle(3,21.6):
        dx=m+' * '+str(round(27*cos(radians(a)),10))
        dy=m+' * '+str(round(27*sin(radians(a)),10))
        holes.append((dx,dy,2.5))
        gear('Planet 36T',36,m,face,5,dx,dy,1,alloy,a+5)
        ring('Planet bush',5,2.5,face,dx,dy,1,green)
        cyl('Planet dowel',2.5,face+' + 6.5 mm',dx,dy,1,gold)
    section('Output cartridge')
    c=ring('Three-pin output carrier',30,9,6,0,0,face+' + 1.5 mm',alloy,holes=holes+bolt(6,15,1.65,30))
    ring('Output bearing package',40,30,7,0,0,face+' + 1.5 mm',gold)
    ring('Output bearing housing',46,40,8,0,0,face+' + 1 mm',navy,holes=bolt(6,43,1.6))
    sheet('Planet carrier',c)

@assembly('02_Precision_wrist_SW40','Precision wrist 40 to 1')
def wrist():
    section('Miniature motor and control')
    ring('Servo casing',25,22,24,0,0,-24,navy)
    ring('Stator',22,15,17,0,0,-17,bronze)
    ring('Magnetic rotor',14.5,4,17,0,0,-17,dark)
    ring('Hollow spindle',4,2,24,0,0,-16,alloy)
    ring('Drive PCB',21,5,1.5,0,0,-22,green)
    box('Embedded control IC',-4,8,-20.5,8,7,1,dark)
    ring('Motor encoder',6,2,1,0,0,-18,gold)
    ring('Back cover',25,3,2,0,0,-26,dark)
    wave()
    section('Output support')
    ring('Crossed roller package',22,'Parameters.FlexBore + 0.8 mm',6,0,0,'Parameters.FaceWidth + 1 mm',alloy)
    ring('Bearing seat',25,22,8,0,0,'Parameters.FaceWidth',navy)
    ring('Output angle scale',21,'Parameters.FlexRoot',1,0,0,'Parameters.FaceWidth + 7 mm',green)
    ring('Wrist flange',25,6,4,0,0,'Parameters.FaceWidth + 8 mm',alloy,holes=bolt(6,13,1.6))

def wave():
    section('Strain wave stage | unloaded tooth profiles')
    teeth=integer('FlexTeeth',int(catalog('sw.z_flex',80)),'Flexible rim tooth count. The ratio is this divided by the tooth difference.')
    difference=integer('ToothDifference',int(catalog('sw.tooth_difference',2)),'Circular spline has this many more teeth. Two gives the radial deflection equal to the module.')
    module=dim('WaveModule',catalog('sw.module_mm',.45),'Tooth module.')
    face=dim('FaceWidth',catalog('sw.face_mm',8),'Tooth face width.')
    pressure=angle_dim('PressureAngle',catalog('sw.pressure_angle_deg',30),'Stub involute pressure angle.')
    addendum=scalar('Addendum',catalog('sw.addendum_coef',.8),'Addendum, in modules.')
    dedendum=scalar('Dedendum',catalog('sw.dedendum_coef',1),'Dedendum, in modules.')
    fillet=scalar('RootFillet',.18,'Root fillet, in modules.')
    shift=scalar('ProfileShift',0,'Reference-profile shift, in modules. The first tooth form is unshifted.')
    wall=dim('Wall',catalog('sw.wall_mm',.45),'Metal under the flexspline tooth root.')
    rim=dim('SplineRim',catalog('sw.spline_rim_mm',3),'Circular spline metal outside the tooth root.')
    section_r=dim('BearingSection',catalog('sw.bearing_section_mm',2),'Radial thickness of the wave-generator bearing.')
    shaft=dim('ShaftRadius',catalog('sw.shaft_diameter_mm',8)/2,'Cam bore. This is the motor shaft radius.')
    formula('CircTeeth','Parameters.FlexTeeth + Parameters.ToothDifference','Circular spline tooth count.','App::PropertyInteger')
    formula('Deflection','Parameters.WaveModule * Parameters.ToothDifference / 2','Radial deflection of the pitch line.')
    formula('FlexBore','Parameters.WaveModule * Parameters.FlexTeeth / 2 - Parameters.WaveModule * Parameters.Dedendum - Parameters.Wall','Flexspline bore radius.')
    formula('FlexRoot','Parameters.FlexBore + Parameters.Wall','Radius under the flexspline tooth root.')
    formula('CircBlank','Parameters.WaveModule * Parameters.CircTeeth / 2 + Parameters.WaveModule * Parameters.Dedendum + Parameters.SplineRim','Circular spline outer radius.')
    formula('CamMajor','Parameters.FlexBore - Parameters.BearingSection + Parameters.Deflection','Cam major radius.')
    formula('CamMinor','Parameters.FlexBore - Parameters.BearingSection - Parameters.Deflection','Cam minor radius.')
    formula('BearingMajor','Parameters.FlexBore + Parameters.Deflection','Ovalized bearing, major radius.')
    formula('BearingMinor','Parameters.FlexBore - Parameters.Deflection','Ovalized bearing, minor radius.')
    gear('Circular spline', 'Parameters.CircTeeth', module, face, 'Parameters.CircBlank', 0, 0, 0, navy,
         '180 deg / Parameters.CircTeeth', True, True, pressure, addendum, dedendum, fillet, shift)
    gear('Flexible rim', teeth, module, face, 'Parameters.FlexBore', 0, 0, 0, alloy,
         0, False, True, pressure, addendum, dedendum, fillet, shift)
    cam=elliptic('Two lobe cam','Parameters.CamMajor','Parameters.CamMinor',face,0,shaft,bronze)
    elliptic('Flexible bearing','Parameters.BearingMajor','Parameters.BearingMinor',face,0,('Parameters.CamMajor','Parameters.CamMinor'),gold)
    ring('Output neck','Parameters.FlexRoot','Parameters.FlexBore',face,0,0,face,green)
    sheet('Wave generator cam',cam)

@assembly('03_Wave_coupon','Wave coupon and bench mount')
def sw():
    wave()
    section('Coupon fixture')
    ring('Cam shaft','Parameters.ShaftRadius','Parameters.ShaftRadius / 3',22,0,0,-14,dark)
    ring('Mounting nest',35,25,8,0,0,0,alloy,holes=bolt(6,30,2))
    ring('Drive-side plate',35,8,4,0,0,-4,navy,holes=bolt(6,30,2))
    ring('Input support bearing',8,'Parameters.ShaftRadius',4,0,0,-4,gold)
    length=dim('DiaphragmLength',catalog('sw.diaphragm_length_mm',40),'Length of the rim extension and the diaphragm past the teeth.')
    wall=dim('DiaphragmWall',catalog('sw.diaphragm_wall_mm',.5),'Diaphragm wall. The outer radius is a slip fit in the flexspline bore.')
    formula('DiaphragmOuter','Parameters.FlexBore - 0.05 mm','Diaphragm outer radius.')
    formula('DiaphragmInner','Parameters.DiaphragmOuter - Parameters.DiaphragmWall','Diaphragm inner radius.')
    ring('Rim extension','Parameters.FlexRoot','Parameters.FlexBore',length,0,0,'Parameters.FaceWidth',green)
    ring('Diaphragm','Parameters.DiaphragmOuter','Parameters.DiaphragmInner',length,0,0,'Parameters.FaceWidth',ice)
    flange=dim('InstrumentRadius',26,'Instrument flange outer radius.')
    bore=dim('InstrumentBore',10,'Instrument flange bore.')
    ring('Instrument flange',flange,bore,4,0,0,'Parameters.FaceWidth + Parameters.DiaphragmLength',alloy,holes=bolt(6,21,1.6))

@assembly('04_Carrier_coupon','Carrier inspection coupon')
def coupon():
    section('Test piece')
    radius=dim('PitchRadius',21.6,'Three pin centres from the reference axis')
    thickness=dim('Thickness',6,'Plate stock')
    holes=[(radius+' * '+str(round(cos(radians(a)),10)),radius+' * '+str(round(sin(radians(a)),10)),2.5) for a in [0,120,240]]
    ring('Carrier bore test plate',30,9,thickness,0,0,0,alloy,holes=holes)

def screw_drive(roller):
    travel=dim('Stroke',100,'Extra length of the guide and screw')
    lead=dim('Lead',4 if roller else 5,'Advance per revolution of the screw')
    section('Motor and guide assembly')
    cyl('Motor envelope',22,43,0,0,-65,navy)
    ring('Encoder band',22,4,5,0,0,-70,green)
    cyl('Motor shaft',4,15,0,0,-22,alloy)
    ring('Coupling motor end',10,4,10,0,0,-17,gold)
    ring('Coupling screw end',10,6,7,0,0,-7,gold)
    ring('Drive support',32,12,7,0,0,0,dark,holes=bolt(2,26,3))
    ring('Thrust pair envelope',12,6,7,0,0,0,alloy)
    for x in [-26,26]:
        cyl('Guide rod',3,travel+' + 76 mm',x,0,0,alloy)
        ring('Linear bushing',5,3,16,x,0,63,gold)
    ring('End plate',32,12,7,0,0,travel+' + 69 mm',navy,holes=bolt(2,26,3))
    ring('End bearing',12,6,7,0,0,travel+' + 69 mm',alloy)
    section('Lead reference and load carriage')
    cyl('Screw pitch cylinder',6,travel+' + 83 mm',0,0,-7,alloy)
    for i in range(6 if roller else 1):
        helix('Thread line '+str(i+1),6.01,lead,travel+' + 60 mm',0,0,8,i*60)
    saddle=ring('Guided saddle',33,14,16,0,0,63,green,holes=bolt(2,26,5)+bolt(2,26,2,90))
    sheet('Guide saddle',saddle)
    if roller:
        bands(63)
    else:
        ring('Ball return nut envelope',14,6.15,32,0,0,55,bronze)
        ring('Nut flange',20,14,4,0,0,79,alloy,holes=bolt(4,17,1.5,45))

def bands(z):
    section('Six-start nut | pitch representation')
    for i in range(2):
        band=ring('Threaded race '+str(i+1),12,9,8,0,0,z+i*8,alloy if i else bronze)
    ring('Race retention sleeve',14,12,16,0,0,z,navy)
    for i in range(6):
        helix('Nut start '+str(i+1),9,4,16,0,0,z,i*60)
    for x,y,a in circle(12,7.5):
        cyl('Satellite pitch body',1.5,16,x,y,z,gold)
        helix('Roller pitch trace',1.501,2/3,16,x,y,z,a)
        cyl('End journal',.75,22,x,y,z-3,dark)
    for offset in [-3,16]:
        ring('Timing annulus envelope',12,9,3,0,0,z+offset,dark)
        ring('Roller carrier',8.95,6.05,3,0,0,z+offset,green,holes=bolt(12,7.5,.8))
    sheet('Short nut race blank',band)

@assembly('05_Linear_ball','Guided ball screw axis')
def ball():
    screw_drive(False)

def prs_parameters():
    """PRS-R0 drivers. Derived radii and the lead stay tied to these."""
    pitch_value=catalog('prs.pitch_mm',1.25)
    trunc_value=catalog('prs.truncation',.30)
    radius_value=catalog('prs.screw_pitch_diameter_mm',16)/2
    pitch=dim('AxialPitch',pitch_value,'Axial pitch of the screw, the rollers and the nut. The lead is the starts times this pitch.')
    starts=integer('Starts',int(catalog('prs.starts',4)),'Screw and nut starts. Another start is another thread body, copied and rotated.')
    trunc=scalar('Truncation',trunc_value,'Share of the sharp 45 degree height removed at the crest and the root.')
    radius=dim('ScrewPitchRadius',radius_value,'Screw pitch radius.')
    engagement=dim('Engagement',catalog('prs.engagement_mm',21.25),'Length of roller and nut thread in mesh.')
    dim('Stroke',catalog('prs.stroke_mm',100),'Nut travel. The screw thread covers the stroke plus the engagement.')
    journal=dim('JournalLength',catalog('prs.journal_length_mm',12),'Screw journal length at each end.')
    dim('JournalRadius',catalog('prs.journal_diameter_mm',10)/2,'Screw journal radius.')
    dim('NutWall',catalog('prs.nut_wall_mm',4),'Nut wall outside the thread root.')
    dim('NutFlange',catalog('prs.nut_flange_thickness_mm',4),'Nut flange thickness.')
    dim('NutFlangeExtra',catalog('prs.nut_flange_extra_mm',6),'Flange metal beyond the nut body.')
    dim('CrownRadius',catalog('prs.crown_radius_mm',12),'Flank crown from the contact model. Across this flank the crown sags well under a micrometre, so the solid uses the straight 45 degree generator. Edit the section sketch to impose a tighter crown.')
    integer('RollerGearTeeth',int(catalog('prs.roller_gear_teeth',16)),'Teeth on each roller. The ring has this many times the starts plus two.')
    dim('GearModule',catalog('prs.gear_module_mm',.25),'Timing gear module.')
    gear_face=dim('GearFace',catalog('prs.gear_face_mm',3),'Timing gear face width.')
    scalar('GearAddendum',catalog('prs.gear_addendum_coef',1),'Timing gear addendum, in modules.')
    scalar('GearDedendum',catalog('prs.gear_dedendum_coef',1.25),'Timing gear dedendum, in modules.')
    angle_dim('GearPressureAngle',catalog('prs.gear_pressure_angle_deg',20),'Timing gear pressure angle.')
    dim('RollerJournal',catalog('prs.roller_end_journal_mm',3),'Roller end-journal length.')
    dim('RollerJournalRadius',1.2,'Roller end-journal radius. Keep it inside the roller root.')
    dim('JournalClearance',catalog('prs.carrier_journal_clearance_mm',.05),'Carrier hole addition on the roller journal radius.')
    count=int(catalog('prs.n_rollers',12)) or 12
    integer('RollerCount',count,'Roller bodies in this file. Copy a roller to add one, then set this count so the angles match.')
    formula('Lead','Parameters.Starts * Parameters.AxialPitch','Advance of the screw per revolution.')
    formula('RollerPitchRadius','Parameters.ScrewPitchRadius / Parameters.Starts','Roller pitch radius. This is what makes the helices match.')
    formula('OrbitRadius','Parameters.ScrewPitchRadius + Parameters.RollerPitchRadius','Distance from the screw axis to a roller axis.')
    formula('NutPitchRadius','Parameters.ScrewPitchRadius + 2 * Parameters.RollerPitchRadius','Nut pitch radius.')
    formula('ThreadLength','Parameters.Stroke + Parameters.Engagement','Screw thread length.')
    formula('ThreadDepth','Parameters.AxialPitch * (1 - Parameters.Truncation) / 4','Radial half-depth of the truncated 45 degree thread.')
    formula('ScrewRootRadius','Parameters.ScrewPitchRadius - Parameters.ThreadDepth','Screw root radius.')
    formula('RollerRootRadius','Parameters.RollerPitchRadius - Parameters.ThreadDepth','Roller root radius.')
    formula('NutRootRadius','Parameters.NutPitchRadius + Parameters.ThreadDepth','Nut thread root radius.')
    formula('NutOuterRadius','Parameters.NutRootRadius + Parameters.NutWall','Nut body outer radius.')
    formula('RingGearTeeth','Parameters.RollerGearTeeth * (Parameters.Starts + 2)','Internal timing ring tooth count.','App::PropertyInteger')
    formula('RingBlank','Parameters.GearModule * Parameters.RingGearTeeth / 2 + Parameters.GearModule * Parameters.GearDedendum + 1.5 mm','Timing ring outer radius.')
    return pitch,pitch_value,trunc,trunc_value,radius,radius_value,engagement,journal,gear_face,count

def screw_threads(length,z,pitch,pitch_value,trunc,trunc_value,radius,radius_value,starts_n):
    cyl('Screw root','Parameters.ScrewRootRadius',length,0,0,z,alloy)
    ribs=[]
    for i in range(starts_n):
        ribs.append(thread_rib('Screw start '+str(i+1),'Parameters.ScrewPitchRadius',radius_value,
            'Parameters.Lead',pitch,pitch_value,trunc,trunc_value,length,z,
            str(i)+' * 360 deg / Parameters.Starts',gold))
    return ribs

def nut_body(z,length,pitch,pitch_value,trunc,trunc_value,starts_n):
    body=ring('Nut body','Parameters.NutOuterRadius','Parameters.NutRootRadius',length,0,0,z,navy)
    flange=ring('Nut flange','Parameters.NutOuterRadius + Parameters.NutFlangeExtra','Parameters.NutRootRadius',
                'Parameters.NutFlange',0,0,z+' - Parameters.NutFlange',alloy)
    ribs=[]
    nut_radius=catalog('prs.nut_pitch_diameter_mm',24)/2
    for i in range(starts_n):
        ribs.append(thread_rib('Nut start '+str(i+1),'Parameters.NutPitchRadius',nut_radius,
            'Parameters.Lead',pitch,pitch_value,trunc,trunc_value,length,z,
            str(i)+' * 360 deg / Parameters.Starts',bronze,internal=True))
    return [body,flange,*ribs]

def one_roller(i,count,z,length,pitch,pitch_value,trunc,trunc_value,with_gear):
    x='Parameters.OrbitRadius * cos('+str(i)+' * 360 deg / Parameters.RollerCount)'
    y='Parameters.OrbitRadius * sin('+str(i)+' * 360 deg / Parameters.RollerCount)'
    roller_radius=catalog('prs.roller_pitch_diameter_mm',4)/2
    cyl('Roller '+str(i+1)+' root','Parameters.RollerRootRadius',length,x,y,z,alloy)
    thread_rib('Roller '+str(i+1)+' thread','Parameters.RollerPitchRadius',roller_radius,
        pitch,pitch,pitch_value,trunc,trunc_value,length,z,0,green,x=x,y=y)
    cyl('Roller '+str(i+1)+' drive journal','Parameters.RollerJournalRadius','Parameters.RollerJournal',x,y,
        z+' - Parameters.RollerJournal',dark)
    cyl('Roller '+str(i+1)+' far journal','Parameters.RollerJournalRadius','Parameters.RollerJournal',x,y,
        z+' + '+length,dark)
    if with_gear:
        gear('Roller '+str(i+1)+' gear','Parameters.RollerGearTeeth','Parameters.GearModule','Parameters.GearFace',
             'Parameters.RollerJournalRadius',x,y,z+' - Parameters.RollerJournal - Parameters.GearFace',gold,
             0,False,False,'Parameters.GearPressureAngle','Parameters.GearAddendum','Parameters.GearDedendum')

@assembly('06_Linear_roller','Planetary roller screw PRS-R0')
def prs():
    pitch,pitch_value,trunc,trunc_value,radius,radius_value,engagement,journal,gear_face,count=prs_parameters()
    starts_n=int(catalog('prs.starts',4))
    section('Screw')
    cyl('Drive journal','Parameters.JournalRadius','Parameters.JournalLength',0,0,0,dark)
    ribs=screw_threads('Parameters.ThreadLength',journal,pitch,pitch_value,trunc,trunc_value,radius,radius_value,starts_n)
    cyl('Tail journal','Parameters.JournalRadius','Parameters.JournalLength',0,0,'Parameters.JournalLength + Parameters.ThreadLength',dark)
    sheet('Screw thread',*ribs)
    section('Nut, rollers and timing gears')
    nut=nut_body(journal,engagement,pitch,pitch_value,trunc,trunc_value,starts_n)
    for i in range(count):
        one_roller(i,count,journal,engagement,pitch,pitch_value,trunc,trunc_value,True)
    gear('Timing ring','Parameters.RingGearTeeth','Parameters.GearModule','Parameters.GearFace','Parameters.RingBlank',
         0,0,journal+' - Parameters.RollerJournal - Parameters.GearFace',navy,'180 deg / Parameters.RingGearTeeth',
         True,False,'Parameters.GearPressureAngle','Parameters.GearAddendum','Parameters.GearDedendum')
    holes=[]
    for i in range(count):
        holes.append(('Parameters.OrbitRadius * cos('+str(i)+' * 360 deg / Parameters.RollerCount)',
                      'Parameters.OrbitRadius * sin('+str(i)+' * 360 deg / Parameters.RollerCount)',
                      'Parameters.RollerJournalRadius + Parameters.JournalClearance'))
    ring('Drive carrier','Parameters.OrbitRadius + Parameters.RollerPitchRadius + Parameters.ThreadDepth',
         'Parameters.ScrewPitchRadius + Parameters.ThreadDepth + 0.4 mm','Parameters.RollerJournal',0,0,
         journal+' - Parameters.RollerJournal',green,holes=holes)
    ring('Far carrier','Parameters.OrbitRadius + Parameters.RollerPitchRadius + Parameters.ThreadDepth',
         'Parameters.ScrewPitchRadius + Parameters.ThreadDepth + 0.4 mm','Parameters.RollerJournal',0,0,
         journal+' + '+engagement,green,holes=holes)
    sheet('Nut',*nut)

@assembly('07_Split_nut','Roller nut detail')
def split():
    pitch,pitch_value,trunc,trunc_value,radius,radius_value,engagement,journal,gear_face,count=prs_parameters()
    starts_n=int(catalog('prs.starts',4))
    section('Nut detail, one roller, engagement length of screw')
    screw_threads(engagement,'0 mm',pitch,pitch_value,trunc,trunc_value,radius,radius_value,starts_n)
    nut_body('0 mm',engagement,pitch,pitch_value,trunc,trunc_value,starts_n)
    one_roller(0,12,'0 mm',engagement,pitch,pitch_value,trunc,trunc_value,True)
    gear('Timing ring','Parameters.RingGearTeeth','Parameters.GearModule','Parameters.GearFace','Parameters.RingBlank',
         0,0,'-Parameters.RollerJournal - Parameters.GearFace',navy,'180 deg / Parameters.RingGearTeeth',
         True,False,'Parameters.GearPressureAngle','Parameters.GearAddendum','Parameters.GearDedendum')

@assembly('08_Edge_cooling','Edge controller and cooling')
def edge():
    electronics(-8)
    cooling(0)
    section('Passive cooling test insert')
    ring('Stator surrogate',43,24,24,0,0,0,bronze)
    for x,y,a in circle(3,32,60):
        cyl('Thermal witness',1.25,1.2,x,y,27,red)
def bed(l,w):
    section('Bed and reference ways')
    thick=dim('BedThickness',20,'Bed extends below the reference face')
    box('Machine base',0,0,'-Parameters.BedThickness',l,w,thick,navy)
    for y in [w*.25,w*.75]:
        box('Linear way',20,y-7,0,l-40,14,10,alloy)

def foot(label,x,y,l,w,height):
    box(label+' table',x,y,10,l,w,12,dark)
    box(label+' riser',x+5,y+4,22,l-10,w-8,height-22,alloy)

@assembly('09_C0_comparator','C0 lead comparator')
def comparator():
    length=dim('BaseLength',catalog('machines.c0_base_length_mm',560),'Granite length. The scale continues on the part axis past the tailstock.')
    width=dim('BaseWidth',catalog('machines.c0_base_width_mm',180),'Granite width.')
    thick=dim('BedThickness',catalog('machines.c0_base_thickness_mm',80),'Granite thickness below the reference face.')
    axis=dim('AxisHeight',catalog('machines.c0_axis_height_mm',140),'Part axis above the reference face. The scale is on this axis.')
    travel=dim('Travel',catalog('machines.c0_travel_mm',150),'Carriage travel, shared by the probe and the scale read head.')
    part_r=dim('PartRadius',catalog('machines.c0_part_diameter_mm',16)/2,'Master radius.')
    part_l=dim('PartLength',catalog('machines.c0_part_length_mm',145),'Master length between the centres.')
    start=dim('PartStart',catalog('machines.c0_part_start_mm',80),'Headstock end of the master, along the travel.')
    center_r=dim('CenterRadius',catalog('machines.c0_center_diameter_mm',8)/2,'Centre radius.')
    probe_r=dim('ProbeRadius',catalog('machines.c0_probe_diameter_mm',8)/2,'Probe stylus radius.')
    abbe=dim('AbbeOffset',catalog('machines.c0_scale_abbe_offset_mm',0),'Sideways departure of the scale from the part axis. Zero keeps the scale on the axis.')
    lift=dim('AbbeLift',catalog('machines.c0_abbe_lift_mm',0),'Vertical departure of the scale from the part axis. Zero keeps the scale on the axis.')
    carriage=dim('CarriageLength',catalog('machines.c0_carriage_length_mm',40),'Shoe length.')
    station=dim('CarriageStation',catalog('machines.c0_carriage_station_mm',70),'Probe position measured from the headstock end of the master. The read head moves by the same amount.')
    scale=dim('ScaleSection',catalog('machines.c0_scale_section_mm',12),'Scale cross section.')
    formula('ScaleStart','Parameters.PartStart + Parameters.PartLength + 120 mm','Where the scale begins, on the part axis past the tailstock.')
    formula('ErrorArm','sqrt(Parameters.AbbeOffset ^ 2 + (Parameters.PartRadius - Parameters.AbbeLift) ^ 2)','Distance from the scale line to the crest contact. A slide angle times this arm is a lead error.')
    section('Bed and ways')
    box('Machine base',0,0,'-Parameters.BedThickness',length,width,thick,navy)
    box('Near way','16 mm',width+' * 0.18 - 8 mm',0,length+' - 32 mm','16 mm','14 mm',alloy)
    box('Far way','16 mm',width+' * 0.82 - 8 mm',0,length+' - 32 mm','16 mm','14 mm',alloy)
    section('Centres and master')
    box('Headstock','12 mm',width+' / 2 - 28 mm',0,'56 mm','56 mm',axis+' - 24 mm',dark)
    box('Tailstock',start+' + '+part_l+' + 36 mm',width+' / 2 - 28 mm',0,'70 mm','56 mm',axis+' - 24 mm',dark)
    cyl('Head centre',center_r,'30 mm',start+' - 30 mm',width+' / 2',axis,gold,X)
    cyl('Lead master',part_r,part_l,start,width+' / 2',axis,alloy,X)
    cyl('Tail centre',center_r,'30 mm',start+' + '+part_l,width+' / 2',axis,dark,X)
    section('Scale on the part axis')
    box('Scale','Parameters.ScaleStart',width+' / 2 - '+scale+' / 2 + '+abbe,axis+' - '+scale+' / 2 + '+lift,travel,scale,scale,ice)
    section('Carriage')
    probe='Parameters.PartStart + Parameters.CarriageStation'
    reader='Parameters.ScaleStart + Parameters.CarriageStation'
    span=reader+' - ('+probe+')'
    for side in ('0.18','0.82'):
        box('Probe shoe '+side,probe+' - '+carriage+' / 2',width+' * '+side+' - 12 mm','14 mm',carriage,'24 mm','10 mm',green)
        box('Scale shoe '+side,reader+' - '+carriage+' / 2',width+' * '+side+' - 12 mm','14 mm',carriage,'24 mm','10 mm',green)
    box('Probe column',probe+' - 8 mm',width+' / 2 - 10 mm','24 mm','16 mm','20 mm',axis+' + '+part_r+' - 8 mm',dark)
    box('Read column',reader+' - 8 mm',width+' / 2 - 10 mm + '+abbe,'24 mm','16 mm','20 mm',axis+' + '+part_r+' - 8 mm',dark)
    box('Bridge',probe,width+' / 2 - 10 mm',axis+' + '+part_r+' + 16 mm',span,'20 mm','12 mm',green)
    cyl('Probe stylus',probe_r,part_r+' + 16 mm',probe,width+' / 2',axis+' + '+part_r+' + 16 mm',bronze,-Z)
    box('Scale read head',reader+' - 14 mm',width+' / 2 - '+scale+' / 2 + '+abbe,axis+' + '+scale+' / 2 + '+lift,'28 mm',scale,'10 mm',red)
    section('Drive and index')
    cyl('Carriage handwheel',18,'8 mm',length+' - 20 mm',width+' / 2','20 mm',dark,X)
    cyl('Carriage screw',5,length+' - 40 mm','20 mm',width+' * 0.18','20 mm',bronze,X)
    cyl('Probe body',8,'36 mm',probe,width+' / 2',axis+' + '+part_r+' + 16 mm',navy,-Z)
    ring('Index plate',40,12,8,start+' - 8 mm',width+' / 2',axis,gold,X)
    cyl('Index encoder',16,'18 mm',start+' - 28 mm',width+' / 2',axis,navy,X)

@assembly('10_Index_nest','Ring error separation jig')
def indexing():
    section('Reference table')
    reach=dim('BaseLength',140,'Stage length')
    box('Granite surrogate',-60,-55,-15,reach,110,15,navy)
    ring('Index bearing',43,18,10,0,0,0,dark)
    platter=ring('Remount platter',45,12,5,0,0,10,alloy,
                 holes=bolt(6,32,1.6)+[(39*cos(radians(a)),39*sin(radians(a)),1) for a in [0,22.5,49.5,180]])
    ring('Replaceable mandrel',17,12,8,0,0,15,bronze)
    flex_gear('80 tooth master',0,0,15,gold)
    for x,y,a in circle(3,32,60):
        cyl('Clamp screw',1.5,12,x,y,10,alloy)
        ring('Clamp shoe',5,1.5,2,x,y,15,green)
    section('Radial probe')
    box('Pillar',50,-9,0,16,18,30,dark)
    cyl('Probe body',5,23,27,0,19,bronze,X)
    cyl('Stylus',.65,8.5,18.5,0,19,red,X)
    sheet('Four-angle index plate',platter)

@assembly('11_Rotary_dyno','R02 rotary dynamometer')
def dyno():
    section('Base and bench datum')
    width=dim('BaseWidth',320,'Expanded from R01 to allocate loading motor clearance')
    axis=dim('AxisHeight',140,'Centerline above the bed top. R02 datum.')
    span=dim('AxisOffset',130,'Centerline across the bed.')
    box('Bed',0,0,-25,860,width,25,navy)
    section('Device under test')
    box('DUT pedestal',82,65,0,48,130,77,dark)
    ring('Interface plate',74,23,12,65,span,axis,alloy,X,holes=bolt(6,61,3.3))
    cyl('Joint test envelope',62,72,77,span,axis,green,X)
    cyl('Output stub',12,30,149,span,axis,gold,X)
    section('Torque measurement')
    for x in (179,362):
        cyl('Flexible coupling',31,62,x,span,axis,bronze,X)
    cyl('Torque rotor input adapter',23,30,241,span,axis,alloy,X)
    cyl('Meter rotor envelope',45,61,271,span,axis,dark,X)
    cyl('Torque rotor output adapter',23,30,332,span,axis,alloy,X)
    ring('Stationary pickup',61,49,32,285,span,axis,ice,X)
    box('Pickup support',285,106,0,32,48,79,alloy)
    section('Load side')
    cyl('Keyed shaft allowance',17.5,54,424,span,axis,alloy,X)
    box('Motor support',478,30,0,239,200,50,dark)
    box('Servo 239 x 180 envelope',478,40,50,239,180,180,navy)
    box('Cable bend allowance',717,88,110,84,84,86,green)
    for y in (20,236):
        box('Removable guard side',45,y,0,428,4,246,ice)
    box('Transparent guard top',45,20,246,428,220,4,ice)
    section('Torque arm')
    dim('ArmRadius',100,'Torque-arm radius. A weight on this radius is the calibration.')
    box('Torque arm','160 mm',span,axis+' - 4 mm','8 mm','Parameters.ArmRadius','8 mm',bronze)
    cyl('Calibration weight',12,'20 mm','164 mm',span+' + Parameters.ArmRadius',axis+' - 24 mm',gold)

@assembly('12_G0_grinder','G0 thread grinder')
def grinder():
    length=dim('BaseLength',catalog('machines.g0_bed_length_mm',520),'Bed length.')
    width=dim('BaseWidth',catalog('machines.g0_bed_width_mm',220),'Bed width.')
    thick=dim('BedThickness',catalog('machines.g0_bed_thickness_mm',70),'Bed thickness.')
    height=dim('CenterHeight',catalog('machines.g0_center_height_mm',110),'Work centerline above the bed.')
    travel=dim('TableTravel',catalog('machines.g0_table_travel_mm',180),'Table travel.')
    wheel_r=dim('WheelRadius',catalog('machines.g0_wheel_diameter_mm',56)/2,'External wheel radius.')
    wheel_w=dim('WheelWidth',catalog('machines.g0_wheel_width_mm',8),'External wheel width.')
    spindle_r=dim('SpindleRadius',catalog('machines.g0_wheel_spindle_diameter_mm',20)/2,'External spindle radius.')
    part_r=dim('PartRadius',catalog('machines.g0_part_diameter_mm',16)/2,'Work radius.')
    part_l=dim('PartLength',catalog('machines.g0_part_length_mm',145),'Work length.')
    dim('Lead',catalog('machines.g0_lead_mm',5),'PRS-R0 lead this grinder is built to. Table advance is this lead times the work angle, divided by 2 pi. Confirm it on C0 with the unhardened set before buying the spindle.')
    dim('AxialPitch',catalog('machines.g0_axial_pitch_mm',1.25),'Axial pitch. Four starts make the lead.')
    integer('Starts',int(catalog('machines.g0_starts',4)),'Starts on the screw the electronic gearbox is built for.')
    dim('LeadMismatch',catalog('machines.g0_lead_mismatch_mm',0.01158),'Cumulative lead mismatch over the mesh. 11.58 micrometres.')
    dim('RollerMatch',catalog('machines.g0_roller_match_mm',0.00108),'Roller-to-roller axial match. 1.08 micrometres.')
    formula('LeadUncertainty','Parameters.LeadMismatch / 4','C0 acceptance for the lead: a quarter of the mismatch.')
    formula('MatchUncertainty','Parameters.RollerMatch / 4','C0 acceptance for the roller match: a quarter of the match. This is the harder of the two.')
    internal_r=dim('InternalWheelRadius',6.825,'Internal wheel radius, 13.65 mm diameter, for the nut bore.')
    internal_w=dim('InternalWheelWidth',6,'Internal wheel width.')
    section('Bed')
    box('Machine base',0,0,'-Parameters.BedThickness',length,width,thick,navy)
    box('Linear way','30 mm',width+' * 0.22 - 7 mm',0,length+' - 60 mm','14 mm','12 mm',alloy)
    box('Linear way far','30 mm',width+' * 0.78 - 7 mm',0,length+' - 60 mm','14 mm','12 mm',alloy)
    section('Workhead')
    box('Workhead','24 mm',width+' / 2 - 50 mm',0,'110 mm','100 mm',height+' - '+part_r,dark)
    cyl('C axis spindle','24 mm','80 mm','30 mm',width+' / 2',height,navy,X)
    cyl('Chuck','20 mm','28 mm','110 mm',width+' / 2',height,dark,X)
    cyl('Work',part_r,part_l,'138 mm',width+' / 2',height,alloy,X)
    section('Wheelhead')
    box('Cross slide','150 mm',width+' / 2 - 30 mm','20 mm',travel,'80 mm',height+' - 30 mm',green)
    cyl('External spindle',spindle_r,'70 mm','160 mm + '+part_l,width+' / 2 + '+part_r+' + '+wheel_r,height,navy,X)
    cyl('External wheel',wheel_r,wheel_w,'145 mm + '+part_l,width+' / 2 + '+part_r+' + '+wheel_r,height,bronze,X)
    cyl('Internal spindle','8 mm','50 mm','160 mm + '+part_l,width+' / 2',height+' + 36 mm',dark,X)
    cyl('Internal wheel',internal_r,internal_w,'145 mm + '+part_l,width+' / 2',height+' + 36 mm',gold,X)
    box('Z scale','120 mm','12 mm',0,travel,'10 mm','12 mm',ice)
    box('Dresser stand','36 mm',width+' - 48 mm',0,'50 mm','36 mm',height,dark)
    cyl('Dresser','8 mm','18 mm','50 mm',width+' - 30 mm',height+' / 2',gold,Y)
    section('Drive, tailstock, coolant')
    cyl('Workhead motor',28,'60 mm','8 mm',width+' / 2',height,navy,X)
    cyl('Workhead encoder',18,'12 mm','68 mm',width+' / 2',height,gold,X)
    box('Tailstock','138 mm + '+part_l,width+' / 2 - 28 mm',0,'56 mm','56 mm',height+' - 24 mm',dark)
    cyl('Tail centre',4,'24 mm','138 mm + '+part_l,'Parameters.BaseWidth / 2',height,gold,-X)
    cyl('Table screw',6,travel,'40 mm',width+' * 0.22','16 mm',bronze,X)
    cyl('Wheel motor',24,'50 mm','230 mm + '+part_l,width+' / 2 + '+part_r+' + '+wheel_r,height,navy,X)
    box('Coolant tank','30 mm','20 mm','-Parameters.BedThickness','120 mm','60 mm','40 mm',ice)
    cyl('Coolant nozzle',3,'30 mm','150 mm + '+part_l,width+' / 2',height+' + '+part_r+' + 8 mm',green,-Z)

@assembly('13_Nut_phasing','Nut phase assembly rig')
def phase():
    bed(280,120)
    section('Opposed fixture spindles')
    for x in [30,180]:
        foot('Holder',x,20,66,80,46)
        cyl('Indexed spindle',24,66,x,60,70,navy,X)
    for x in [96,148]:
        ring('Retaining collet',18,12,32,x,60,70,alloy,X)
    for x in [128,136]:
        ring('Test band',12,9,8,x,60,70,gold if x==128 else bronze,X)
    ring('Removable locking sleeve',15,12,16,128,60,70,green,X)
    cyl('Alignment arbor',8.9,84,96,60,70,alloy,X)
    cyl('Angular reference',24,10,246,60,70,ice,X)
    box('Displacement sensor',110,7,0,34,14,74,dark)
    cyl('Readout tip',2,24,136,21,70,red,Y)

@assembly('14_Thermal_press','Three zone heat bridge rig')
def thermal():
    section('Cold plate and ring stack')
    thick=dim('PlateThickness',15,'Cold plate blank')
    box('Cold plate',-75,-75,'-Parameters.PlateThickness',150,150,thick,navy)
    ring('Test annulus',44,17,6,0,0,0,alloy)
    for x,y,a in circle(3,30,60):
        ring('Heater sector',44,17,3,0,0,6,bronze,arc=116,turn=a-58)
        ring('Interface sample',44,17,1,0,0,9,green,arc=116,turn=a-58)
        ring('Independent shoe',44,17,6,0,0,10,dark,arc=116,turn=a-58)
        cyl('Force transducer',9,10,x,y,16,ice)
        cyl('Loading plunger',4,50,x,y,26,gold)
        cyl('Adjuster knob',9,6,x,y,76,navy)
    section('Bridge and guides')
    for x,y,a in circle(4,78,45):
        cyl('Column',5,75,x,y,0,alloy)
    plate=ring('Bridge plate',86,10,10,0,0,62,alloy,holes=bolt(4,78,5.1,45)+bolt(3,30,4.1,60))
    sheet('Load bridge',plate)

@assembly('15_Flank_finisher','Local finishing cell')
def finisher():
    bed(400,260)
    section('Index and electrolyte tray')
    box('Work platform',40,40,10,158,177,14,dark)
    cyl('Rotary index',65,32,117,130,24,navy)
    ring('Masked work nest',47,18,9,117,130,56,alloy)
    flex_gear('Trial flexspline',117,130,65,bronze)
    ring('Splash collar',67,63,27,117,130,56,ice)
    section('Nozzle motion')
    box('Column base',255,40,10,95,179,18,dark)
    box('Vertical column',273,92,28,62,76,175,navy)
    box('Radial feed',129,111,145,144,38,30,green)
    cyl('Insulated lance',7,57,145,130,88,alloy)
    cyl('Nozzle neck',2,19,145,130,69,dark)
    cyl('Local nozzle',.8,9,136,130,69,gold,X)
    box('Fluid recovery envelope',43,38,-83,203,176,63,ice)

@assembly('16_Winding','Coil winding fixture')
def winding():
    bed(415,170)
    section('Coil spindle')
    foot('Spindle',28,29,96,112,61)
    cyl('Winder servo',31,91,33,85,92,navy,X)
    cyl('Mandrel',7,128,124,85,92,alloy,X)
    for x in (150,219):
        ring('Bobbin cheek',29,7,4,x,85,92,gold,X)
    ring('Winding pack',24,7,65,154,85,92,bronze,X)
    section('Wire feed')
    foot('Traverse',269,29,92,112,79)
    box('Guide arm',201,68,134,140,18,15,dark)
    box('Guide post',302,71,79,25,12,55,green)
    ring('Wire eye',6,1.5,10,207,72,124,gold)
    cyl('Tension shaft',6,48,323,115,79,alloy)
    ring('Tension pulley',18,6,18,323,115,92,bronze)

@assembly('17_Rotor_balance','Rotor balancing fixture')
def balance():
    bed(395,165)
    section('Instrumented supports')
    for x in [68,285]:
        foot('Bearing stand',x,25,44,115,68)
        ring('Instrumented bearing',22,7,24,x+10,82,90,ice,X)
        box('Vibration sensor',x+7,107,68,24,14,13,red)
    cyl('Arbor',7,323,32,82,90,alloy,X)
    ring('Unbalanced rotor surrogate',43,7,98,148,82,90,navy,X)
    for x in [138,246]:
        ring('Trim disc',43,7,10,x,82,90,gold,X,holes=bolt(12,34,2))
    box('Tachometer stand',158,2,0,32,21,100,dark)
    cyl('Phase pickup',4,14,174,23,90,green,Y)

@assembly('18_Potting','Stator potting and centring')
def potting():
    section('Concentric fixture')
    thick=dim('BaseThickness',15,'Fixture base thickness')
    cyl('Base disc',77,thick,0,0,'-Parameters.BaseThickness',navy)
    ring('Centring arbor',24,6,40,0,0,0,alloy)
    ring('Coil pack surrogate',43,24.5,24,0,0,0,bronze)
    ring('Potting clearance',45,43,24,0,0,0,green)
    for a in [0,180]:
        ring('Split mould',58,45,28,0,0,0,dark,arc=179,turn=a)
    ring('Fill plate',70,24.5,6,0,0,28,alloy,holes=bolt(6,64,3)+bolt(6,38,4))
    for x,y,a in circle(6,64):
        cyl('Tie stud',2.9,38,x,y,0,gold)

@assembly('19_Linear_bench','Linear force test frame')
def linear():
    section('Reaction structure')
    thick=dim('BaseThickness',26,'Base thickness')
    dim('BaseLength',260,'Base length.')
    dim('BaseWidth',180,'Base width.')
    col=dim('ColumnOffset',95,'Distance from the load axis to each guide column.')
    colr=dim('ColumnRadius',14,'Guide column radius.')
    cross=dim('CrossheadThickness',22,'Crosshead thickness.')
    crossr=dim('CrossheadRadius',125,'Crosshead radius.')
    test=dim('TestLength',160,'Length of the actuator under test.')
    testr=dim('TestRadius',33,'Radius of the actuator under test.')
    rod=dim('ThrustRodLength',81,'Thrust rod length above the actuator.')
    cell=dim('ForceCellLength',35,'Force cell length.')
    cellr=dim('ForceCellRadius',35,'Force cell radius.')
    load=dim('LoadRodLength',42,'Load rod length.')
    drive_l=dim('ReactionDriveLength',120,'Reaction drive length.')
    driver=dim('ReactionDriveRadius',46,'Reaction drive radius.')
    formula('LowerCrosshead','Parameters.TestLength + Parameters.ThrustRodLength','Height of the lower crosshead.')
    formula('CellStart','Parameters.LowerCrosshead + Parameters.CrossheadThickness','Start of the force cell.')
    formula('LoadStart','Parameters.CellStart + Parameters.ForceCellLength','Start of the load rod.')
    formula('DriveStart','Parameters.LoadStart + Parameters.LoadRodLength','Start of the reaction drive.')
    formula('UpperCrosshead','Parameters.DriveStart + Parameters.ReactionDriveLength','Height of the upper crosshead.')
    formula('ColumnLength','Parameters.UpperCrosshead + Parameters.CrossheadThickness + 18 mm','Guide column length.')
    box('Reaction base','-Parameters.BaseLength / 2','-Parameters.BaseWidth / 2','-Parameters.BaseThickness',P('BaseLength'),P('BaseWidth'),thick,navy)
    for s in ('','-'):
        cyl('Guide column',colr,P('ColumnLength'),s+col,0,0,alloy)
    holes=bolt_x(2,col,colr+' + 0.1 mm')
    for z in (P('LowerCrosshead'),P('UpperCrosshead')):
        ring('Crosshead',crossr,'18 mm',cross,0,0,z,dark,holes=holes)
    section('Test and load train')
    cyl('Test cylinder',testr,test,0,0,0,green)
    cyl('Guided thrust rod',12,rod,0,0,test,alloy)
    cyl('Crosshead spigot',17.9,cross,0,0,P('LowerCrosshead'),bronze)
    cyl('Force cell envelope',cellr,cell,0,0,P('CellStart'),ice)
    cyl('Load rod',13,load,0,0,P('LoadStart'),alloy)
    cyl('Reaction drive envelope',driver,drive_l,0,0,P('DriveStart'),navy)
    box('Independent displacement scale','-Parameters.CrossheadRadius','Parameters.BaseWidth / 4',0,15,8,P('UpperCrosshead'),ice)
    box('Scale read head','-Parameters.CrossheadRadius - 3 mm','Parameters.BaseWidth / 4 - 3 mm',test+' + 40 mm',22,14,16,red)
    box('Force readout','Parameters.BaseLength / 4','-Parameters.BaseWidth / 2 + 10 mm',0,40,24,18,green)
    cyl('Stroke stop',8,'12 mm',0,0,test,gold)

@assembly('20_Precision_calibration','Small torque calibration')
def calibration():
    section('Angular reference and arm')
    thick=dim('PlateThickness',14,'Base thickness')
    box('Reference base',-60,-60,'-Parameters.PlateThickness',230,120,thick,navy)
    cyl('Wrist reference fixture',31,50,0,0,0,dark)
    ring('Angle scale',27,6,5,0,0,50,gold)
    box('100 mm lever blank',-10,-8,55,120,16,5,alloy)
    section('Force and displacement probes')
    box('Reaction support',85,35,0,30,20,76,green)
    cyl('Low range load cell',8,20,100,15,57.5,bronze,Y)
    cyl('Contact pad',2,7,100,8,57.5,alloy,Y)
    box('Optical sensor stand',130,-50,0,18,40,73,dark)
    box('Optical head',85,-48,50,45,18,18,ice)


def thread_sample(label,x,pitch_radius,lead,starts,span,internal=False):
    section(label)
    radii=(pitch_radius+.14,pitch_radius-.13) if internal else (pitch_radius-.14,pitch_radius+.13)
    if internal:
        ring('Thread support',12,radii[0],span+1,x,0,0,navy)
    else:
        cyl('Root cylinder',radii[0],span+1,x,0,0,alloy)
    for i in range(starts):
        angle=360*i/starts
        path=node('Part::Helix',label+' helix')
        path.Radius=pitch_radius
        drive(path,'Pitch',lead)
        path.Height=span
        profile=node('Sketcher::SketchObject',label+' flank section')
        profile.Placement=App.Placement(V(0,0,0),App.Rotation(X,90))
        pts=[(radii[0],-.21),(radii[1],-.04),(radii[1],.04),(radii[0],.21)]
        for j,(r,t) in enumerate(pts):
            p,q=pts[(j+1)%4]
            profile.addGeometry(Part.LineSegment(V(r,t,0),V(p,q,0)),False)
        for j in range(4):
            profile.addConstraint(Sketcher.Constraint('Coincident',j,2,(j+1)%4,1))
        sweep=node('Part::Sweep',label+' start '+str(i+1))
        sweep.Sections=[profile]
        sweep.Spine=(path,[])
        sweep.Solid=True
        sweep.Frenet=True
        place(sweep,(x,0,.5),Z,angle)
        path.Visibility=profile.Visibility=False
        show(sweep,bronze if internal else gold)

def flex_gear(label,x,y,z,color):
    teeth=integer('FlexTeeth',int(catalog('sw.z_flex',80)),'Tooth count.')
    module=dim('WaveModule',catalog('sw.module_mm',.45),'Module.')
    face=dim('FaceWidth',catalog('sw.face_mm',8),'Face width.')
    bore=dim('FlexBore',catalog('sw.flex_bore_radius',17.1),'Bore radius.')
    pressure=angle_dim('PressureAngle',catalog('sw.pressure_angle_deg',30),'Pressure angle.')
    addendum=scalar('Addendum',catalog('sw.addendum_coef',.8),'Addendum, in modules.')
    dedendum=scalar('Dedendum',catalog('sw.dedendum_coef',1),'Dedendum, in modules.')
    fillet=scalar('RootFillet',.18,'Root fillet, in modules.')
    return gear(label,teeth,module,face,bore,x,y,z,color,0,False,True,pressure,addendum,dedendum,fillet)

@assembly('21_Thread_sections','Thread section studies')
def thread():
    pitch,pitch_value,trunc,trunc_value,radius,radius_value,engagement,journal,gear_face,count=prs_parameters()
    section('One pitch of each member')
    shown=dim('ShownLength',2.5,'Length of this study thread. Two pitches of the 1.25 mm thread.')
    thread_rib('Screw flank','Parameters.ScrewPitchRadius',radius_value,'Parameters.Lead',pitch,pitch_value,trunc,trunc_value,shown,0,0,gold)
    thread_rib('Nut flank','Parameters.NutPitchRadius',catalog('prs.nut_pitch_diameter_mm',24)/2,'Parameters.Lead',pitch,pitch_value,trunc,trunc_value,shown,0,0,bronze,internal=True,x=28)
    thread_rib('Roller flank','Parameters.RollerPitchRadius',catalog('prs.roller_pitch_diameter_mm',4)/2,pitch,pitch,pitch_value,trunc,trunc_value,shown,0,0,green,x=48)

@assembly('22_Liquid_jacket','Parallel cooling jacket')
def jacket():
    section('Split flow annular jacket')
    inner=dim('ContactRadius',43,'Clear bore to match stator yoke')
    ring('Inner heat liner',45,inner,24,0,0,0,bronze)
    ring('Outer jacket sleeve',51,49,24,0,0,0,navy)
    for a in (0,180):
        ring('Flow divider',49,45,24,0,0,0,alloy,arc=3,turn=a-1.5)
    holes=bolt(2,47,1.25,90)
    flange=ring('Inlet cap',51,43,3,0,0,24,green,holes=holes)
    ring('Return cap',51,43,3,0,0,-3,ice,holes=holes)
    for side in [-1,1]:
        ring('Inlet stub',2.8,1.25,8,0,47*side,27,bronze)
        ring('Return stub',2.8,1.25,8,0,47*side,-11,alloy)
    sheet('Ported cap',flange)

@assembly('23_Gripper','Precision opposed jaws')
def gripper():
    section('Small force actuator')
    h=dim('BaseThickness',7,'Stationary bed')
    box('Backbone',-72,-24,'-Parameters.BaseThickness',144,48,h,navy)
    for y in [-15,15]:
        cyl('Guide',3,112,-56,y,11,alloy,X)
    for x in [-61,53]:
        box('End support',x,-22,0,8,44,7,dark)
        ring('Bearing block',7,3,8,x,0,14,gold,X)
    cyl('Opposed screw pitch cylinder',3,123,-62,0,14,alloy,X)
    helix('Right lead',3.01,2,49,-50,0,14,axis=X)
    left=helix('Left lead',3.01,2,49,1,0,14,axis=X)
    left.LocalCoord=1
    cyl('Motor',13,35,-97,0,14,navy,X)
    for x in [-35,35]:
        carriage=raw_cyl('Screw seat',3.05,16,(0,0,0),X)
        stock=node('Part::Box','Carriage blank')
        stock.Length=16
        stock.Width=42
        stock.Height=18
        place(stock,(0,-21,-9))
        sliding=cut('Screw clearance',stock,carriage)
        for y in [-15,15]:
            sliding=cut('Guided block',sliding,raw_cyl('Guide bore',3.05,16,(0,y,-3),X))
        show(place(sliding,(x-8,0,14)),green)
        box('Finger',x-5,-8,23,10,16,43,alloy)
        box('Force pad',x+5 if x<0 else x-7,-8,44,2,16,22,bronze)

@assembly('24_Wall_fixture','Flexspline wall coupon')
def wall_fixture():
    """Three plain rings on an expanding mandrel, then a jaw pair that reads the wall."""
    bore=dim('FlexBore',catalog('sw.flex_bore_radius',17.1),'Finished bore radius. This is the datum the wall is turned from.')
    wall=dim('Wall',catalog('sw.wall_mm',.45),'Target wall under the future tooth root. No teeth on this coupon.')
    face=dim('FaceWidth',catalog('sw.face_mm',8),'Axial length of each ring.')
    gap=dim('Spacer',4,'Face gap between rings so the outside can be turned and measured.')
    fit=dim('FitClearance',.02,'Radial slip of a ring onto the sleeve before the taper expands it.')
    thick=dim('SleeveThick',1.5,'Sleeve radial thickness. The slit lets the taper open it onto the bore.')
    expand=dim('Expansion',.06,'Taper growth along the sleeve. This is the grip, not a crush of the wall.')
    slit=dim('SlitWidth',1.2,'Sleeve slit. One slit, so the sleeve stays one piece.')
    deflection=dim('Deflection',catalog('sw.module_mm',.45),'Radial ovalization the cam will impose. For this tooth difference it equals the module.')
    scalar('AllowableMPa',280,'Ovalization screen, MPa, fully reversed. Thicker than StressWall fails it.')
    scalar('ModulusMPa',186000,'18Ni-250 modulus, MPa, used only to turn the stress screen into a thickness.')
    angle_dim('Clock',0,'Turns the witness mark under the jaws. The plain ring itself does not show a clock.')
    formula('NeutralRadius','Parameters.FlexBore + Parameters.Wall / 2','Mid-wall radius. Ovalization uses this, not the pitch radius.')
    formula('SleeveLength','3 * Parameters.FaceWidth + 2 * Parameters.Spacer','Sleeve length under the three rings and two spacers.')
    formula('StressWall','(Parameters.AllowableMPa / Parameters.ModulusMPa) * (2 * Parameters.NeutralRadius ^ 2) / (3 * Parameters.Deflection)','Wall at which ovalization reaches the screen. The target is thinner than this.')
    section('Expanding mandrel and three blanks')
    arbor=node('Part::Cone','Expanding arbor')
    arbor.Label='Expanding arbor'
    drive(arbor,'Radius1','Parameters.FlexBore - Parameters.SleeveThick - Parameters.Expansion')
    drive(arbor,'Radius2','Parameters.FlexBore - Parameters.SleeveThick')
    drive(arbor,'Height','Parameters.SleeveLength + 8 mm')
    show(place(arbor,('10 mm',0,0),X),dark)
    sleeve=slotted_sleeve()
    for i in range(3):
        x=str(i)+' * (Parameters.FaceWidth + Parameters.Spacer) + 16 mm'
        blank=ring('Wall blank '+str(i+1),'Parameters.FlexBore + Parameters.Wall','Parameters.FlexBore','Parameters.FaceWidth',x,0,0,alloy,X)
        if i==0:
            first=blank
        if i<2:
            sx=str(i)+' * (Parameters.FaceWidth + Parameters.Spacer) + 16 mm + Parameters.FaceWidth'
            ring('Face spacer '+str(i+1),'Parameters.FlexBore + 0.2 mm','Parameters.FlexBore - Parameters.FitClearance + 0.04 mm','Parameters.Spacer',sx,0,0,green,X)
    ring('Draw nut','Parameters.FlexBore - 0.4 mm','Parameters.FlexBore - Parameters.SleeveThick - 1 mm','8 mm','16 mm + Parameters.SleeveLength',0,0,navy,X)
    section('Wall jaws on one diameter')
    station=dim('GaugeCenter',90,'Distance of the measuring station from the mandrel axis.')
    ring('Gauge blank','Parameters.FlexBore + Parameters.Wall','Parameters.FlexBore','Parameters.FaceWidth',0,station,0,gold)
    box('Clock mark','(Parameters.FlexBore + Parameters.Wall) * cos(Parameters.Clock) - 0.7 mm',
        station+' + (Parameters.FlexBore + Parameters.Wall) * sin(Parameters.Clock) - 0.7 mm',
        'Parameters.FaceWidth - 1.4 mm','1.4 mm','1.4 mm','1.2 mm',red)
    box('Inner jaw','-Parameters.FlexBore',station+' - 1.5 mm','Parameters.FaceWidth / 2 - 1.5 mm','6 mm','3 mm','3 mm',bronze)
    box('Outer jaw','-(Parameters.FlexBore + Parameters.Wall) - 8 mm',station+' - 1.5 mm','Parameters.FaceWidth / 2 - 1.5 mm','8 mm','3 mm','3 mm',red)
    box('Jaw bridge','-(Parameters.FlexBore + Parameters.Wall) - 8 mm',station+' - 2 mm','Parameters.FaceWidth + 2 mm',
        'Parameters.FlexBore + Parameters.Wall + 14 mm','4 mm','4 mm',dark)
    box('Outer drop','-(Parameters.FlexBore + Parameters.Wall) - 6 mm',station+' - 1.5 mm','Parameters.FaceWidth / 2 + 1.5 mm',
        '4 mm','3 mm','Parameters.FaceWidth / 2 + 0.5 mm',dark)
    box('Inner drop','-Parameters.FlexBore + 2 mm',station+' - 1.5 mm','Parameters.FaceWidth / 2 + 1.5 mm',
        '3 mm','3 mm','Parameters.FaceWidth / 2 + 0.5 mm',dark)
    sheet('Plain wall blank',first)
    sheet('Jaw pair',sleeve)

def slotted_sleeve():
    length='Parameters.SleeveLength'
    outer=raw_cyl('Sleeve blank','Parameters.FlexBore - Parameters.FitClearance',length,(0,0,0))
    bore=raw_cyl('Sleeve bore','Parameters.FlexBore - Parameters.FitClearance - Parameters.SleeveThick',1,(0,0,-1))
    bore.setExpression('Height',outer.Name+'.Height + 2 mm')
    tube=cut('Sleeve tube',outer,bore)
    tool=node('Part::Box','Sleeve slit tool')
    drive(tool,'Length','Parameters.SleeveThick + 1.2 mm')
    drive(tool,'Width','Parameters.SlitWidth')
    drive(tool,'Height','Parameters.SleeveLength + 2 mm')
    place(tool,('Parameters.FlexBore - Parameters.FitClearance - Parameters.SleeveThick','-Parameters.SlitWidth / 2','-1 mm'))
    body=cut('Expanding sleeve',tube,tool)
    stash(tool)
    return show(place(body,('16 mm',0,0),X),bronze)

@assembly('25_EDM_coupon','Wire EDM tooth and space')
def edm():
    """One flexspline tooth, one circular-spline space, and the turned ellipse."""
    teeth=integer('FlexTeeth',int(catalog('sw.flex_teeth',80)),'Flexible rim tooth count.')
    integer('ToothDifference',int(catalog('sw.tooth_difference',2)),'Circular spline has this many more teeth.')
    module=dim('WaveModule',catalog('sw.module_mm',.45),'Module. A 30 degree stub involute, zero profile shift.')
    face=dim('FaceWidth',catalog('sw.face_mm',8),'Face width. This is the wire-EDM thickness.')
    pressure=angle_dim('PressureAngle',catalog('sw.pressure_angle_deg',30),'Pressure angle.')
    addendum=scalar('Addendum',catalog('sw.addendum_coef',.8),'Addendum, in modules.')
    dedendum=scalar('Dedendum',catalog('sw.dedendum_coef',1),'Dedendum, in modules.')
    fillet=scalar('RootFillet',catalog('sw.root_fillet_coef',.18),'Root fillet, in modules.')
    shift=scalar('ProfileShift',catalog('sw.profile_shift',0),'Profile shift. Zero on the first cut.')
    dim('Wall',catalog('sw.wall_mm',.45),'Wall under the future tooth root.')
    dim('SplineRim',catalog('sw.spline_rim_mm',3),'Circular spline rim beyond the root.')
    dim('BearingSection',catalog('sw.bearing_section_mm',2),'Bearing section between the cam and the flexspline bore.')
    shaft=dim('ShaftRadius',catalog('sw.shaft_diameter_mm',8)/2,'Cam bore. This is the motor shaft radius.')
    angle_dim('SectorAngle',6,'Pie kept around one tooth. Widen it if a root fillet is clipped.')
    dim('Explode',16,'Axial gap between the tooth, the space, and the ellipse so each can be machined on its own.')
    formula('CircTeeth','Parameters.FlexTeeth + Parameters.ToothDifference','Circular spline tooth count.','App::PropertyInteger')
    formula('Deflection','Parameters.WaveModule * Parameters.ToothDifference / 2','Radial deflection of the pitch line.')
    formula('FlexBore','Parameters.WaveModule * Parameters.FlexTeeth / 2 - Parameters.WaveModule * Parameters.Dedendum - Parameters.Wall','Flexspline bore radius.')
    formula('CircBlank','Parameters.WaveModule * Parameters.CircTeeth / 2 + Parameters.WaveModule * Parameters.Dedendum + Parameters.SplineRim','Circular spline outer radius.')
    formula('CamMajor','Parameters.FlexBore - Parameters.BearingSection + Parameters.Deflection','Cam major radius.')
    formula('CamMinor','Parameters.FlexBore - Parameters.BearingSection - Parameters.Deflection','Cam minor radius.')
    formula('WedgeRadius','Parameters.CircBlank + 8 mm','Pie radius. It stays outside the circular spline.')
    section('One tooth, one space, turned ellipse')
    flex=gear('Flexible tooth form',teeth,module,face,'Parameters.FlexBore',0,0,0,alloy,
              0,False,True,pressure,addendum,dedendum,fillet,shift,quiet=True)
    tooth=intersect('Flexspline tooth',flex,wedge('Flex wedge'),alloy,0)
    space_form=gear('Circular space form','Parameters.CircTeeth',module,face,'Parameters.CircBlank',0,0,0,navy,
                    '180 deg / Parameters.CircTeeth',True,True,pressure,addendum,dedendum,fillet,shift,quiet=True)
    space=intersect('Circular spline space',space_form,wedge('Space wedge'),navy,'Parameters.FaceWidth + Parameters.Explode')
    cam=elliptic('Turned ellipse','Parameters.CamMajor','Parameters.CamMinor',face,
                 '-(Parameters.FaceWidth + Parameters.Explode)',shaft,bronze)
    sheet('Flexspline tooth',tooth)
    sheet('Circular spline space',space)
    sheet('Turned ellipse',cam)

@assembly('26_Age_plate','Flexspline age support')
def age_plate():
    """Toothed rings sit on their faces. The expanding mandrel stays out of the furnace."""
    dim('FlexBore',catalog('sw.flex_bore_radius',17.1),'Bore radius. The same datum as the wall coupon.')
    dim('Wall',catalog('sw.wall_mm',.45),'Wall under the tooth root. Teeth are already cut. This solid is the wall the plate has to clear.')
    dim('FaceWidth',catalog('sw.face_mm',8),'Ring face. The ring sits on this face.')
    dim('RingGap',8,'Clearance between outside diameters so the rings do not touch.')
    dim('PlateThickness',12,'Plate thickness. The plate carries the rings. It does not grip them.')
    scalar('AgeCelsius',482,'NASA 18Ni-250 age, 900 F, degrees C. Confirm with the treater. Not a result from our furnace.')
    scalar('AgeHours',3,'Hold time for that starting cycle, hours.')
    dim('Deflection',catalog('sw.module_mm',.45),'Radial ovalization the cam imposes. For this tooth difference it equals the module.')
    scalar('AllowableMPa',280,'Ovalization screen, MPa. A wall thicker than StressWall fails it.')
    scalar('ModulusMPa',186000,'18Ni-250 modulus, MPa.')
    formula('NeutralRadius','Parameters.FlexBore + Parameters.Wall / 2','Mid-wall radius.')
    formula('StressWall','(Parameters.AllowableMPa / Parameters.ModulusMPa) * (2 * Parameters.NeutralRadius ^ 2) / (3 * Parameters.Deflection)','Wall at which ovalization reaches the screen. The target is thinner than this.')
    formula('Pitch','2 * (Parameters.FlexBore + Parameters.Wall) + Parameters.RingGap','Distance between ring centres.')
    dim('CircBlank',catalog('sw.circ_outer_radius',21.9),'Circular spline outer radius. This ring ages with the flexspline.')
    formula('PlateLength','3 * Parameters.Pitch + 2 * Parameters.CircBlank + 16 mm','Plate length. Three flexspline rings and one circular spline.')
    formula('PlateWidth','2 * Parameters.CircBlank + 16 mm','Plate width. The circular spline sets the width.')
    section('Free rings, face down')
    box('Age plate',0,0,0,'Parameters.PlateLength','Parameters.PlateWidth','Parameters.PlateThickness',navy)
    first=None
    for i in range(3):
        x='8 mm + Parameters.FlexBore + Parameters.Wall + '+str(i)+' * Parameters.Pitch'
        y='Parameters.PlateWidth / 2'
        blank=ring('Aged flexspline '+str(i+1),'Parameters.FlexBore + Parameters.Wall','Parameters.FlexBore','Parameters.FaceWidth',x,y,'Parameters.PlateThickness',alloy)
        if i==0:
            first=blank
            box('Clock mark',x+' + Parameters.FlexBore + Parameters.Wall - 1.2 mm',y+' - 0.6 mm',
                'Parameters.PlateThickness + Parameters.FaceWidth - 1.2 mm','1.2 mm','1.2 mm','1 mm',red)
    ring('Aged circular spline','Parameters.CircBlank','Parameters.CircBlank - 3 mm','Parameters.FaceWidth',
         '8 mm + 3 * Parameters.Pitch + Parameters.CircBlank','Parameters.PlateWidth / 2','Parameters.PlateThickness',bronze)
    sheet('Aged ring',first)

@assembly('27_T0_lathe','T0 blank lathe')
def lathe():
    """Swing clears the circular spline and the housing. No C axis.

    Calculated demand about 385 W. Fitted motor 550 W.
    Spindle 25 mm. Roughing deflection is above 1 um, so the wall is a finishing pass.
    """
    dim('SwingDiameter',80,'Largest diameter over the bed.')
    dim('CenterDistance',200,'Distance between centres.')
    dim('AxisHeight',80,'Spindle axis above the bed.')
    dim('SpindleDiameter',25,'Spindle diameter. Sized so a 250 N cut deflects under 1 um at 40 mm overhang.')
    scalar('MotorWatt',550,'Planning motor power, watts. Not a measured cut.')
    formula('BedLength','Parameters.CenterDistance + 160 mm','Bed length.')
    formula('SpindleRadius','Parameters.SpindleDiameter / 2','Spindle radius.')
    section('Bed and headstock')
    box('Bed',0,0,'-40 mm','Parameters.BedLength','90 mm','40 mm',navy)
    box('Near way','20 mm','12 mm',0,'Parameters.BedLength - 40 mm','14 mm','12 mm',alloy)
    box('Far way','20 mm','64 mm',0,'Parameters.BedLength - 40 mm','14 mm','12 mm',alloy)
    box('Headstock','16 mm','15 mm',0,'70 mm','60 mm','Parameters.AxisHeight',dark)
    cyl('Spindle','Parameters.SpindleRadius','56 mm','30 mm','45 mm','Parameters.AxisHeight',alloy,X)
    ring('Front bearing',22,'Parameters.SpindleRadius',12,'40 mm','45 mm','Parameters.AxisHeight',gold,X)
    ring('Rear bearing',22,'Parameters.SpindleRadius',12,'62 mm','45 mm','Parameters.AxisHeight',gold,X)
    cyl('Chuck',28,'24 mm','86 mm','45 mm','Parameters.AxisHeight',dark,X)
    section('Drive')
    cyl('Spindle motor',28,'70 mm','0 mm','45 mm','20 mm',navy,X)
    cyl('Motor pulley',16,'10 mm','70 mm','45 mm','20 mm',bronze,X)
    cyl('Spindle pulley',22,'10 mm','20 mm','45 mm','Parameters.AxisHeight',bronze,X)
    box('Belt','30 mm','40 mm','20 mm','40 mm','8 mm','60 mm',dark)
    section('Carriage')
    box('Carriage','120 mm','18 mm','12 mm','50 mm','54 mm','16 mm',green)
    box('Cross slide','128 mm','22 mm','28 mm','34 mm','46 mm','14 mm',bronze)
    box('Compound','132 mm','30 mm','42 mm','26 mm','30 mm','10 mm',alloy)
    box('Tool post','136 mm','40 mm','52 mm','16 mm','16 mm','18 mm',dark)
    box('Tool','150 mm','44 mm','58 mm','22 mm','8 mm','8 mm',gold)
    cyl('Cross handwheel',14,'8 mm','145 mm','78 mm','36 mm',dark,Y)
    cyl('Carriage handwheel',16,'8 mm','Parameters.BedLength - 16 mm','45 mm','18 mm',dark,X)
    cyl('Leadscrew',6,'Parameters.BedLength - 40 mm','20 mm','45 mm','18 mm',bronze,X)
    section('Tailstock and work')
    box('Tailstock','Parameters.CenterDistance + 70 mm','17 mm',0,'50 mm','56 mm','Parameters.AxisHeight - 16 mm',dark)
    cyl('Tail quill',8,'36 mm','Parameters.CenterDistance + 50 mm','45 mm','Parameters.AxisHeight',alloy,X)
    cyl('Tail centre',4,'20 mm','Parameters.CenterDistance + 86 mm','45 mm','Parameters.AxisHeight',gold,X)
    cyl('Tail handwheel',14,'8 mm','Parameters.CenterDistance + 120 mm','45 mm','Parameters.AxisHeight',dark,X)
    cyl('Work',8,'Parameters.CenterDistance - 40 mm','110 mm','45 mm','Parameters.AxisHeight',alloy,X)
    box('Chip tray','40 mm','8 mm','-52 mm','Parameters.BedLength - 80 mm','74 mm','12 mm',alloy)

@assembly('28_E0_wire_edm','E0 wire EDM')
def wire_edm():
    """X and Y only. The teeth are straight through the face, so there is no taper axis.

    Dielectric 15 to 25 uS/cm. Wire tension 8 to 30 N. Flush 3 to 6 bar.
    Guides sit 2 mm from each face.
    """
    dim('TableTravel',80,'X and Y travel. It clears the circular spline.')
    dim('WireDiameter',0.25,'Wire diameter.')
    dim('WorkHeight',8,'Tooth face. The guides clear this height.')
    dim('GuideClearance',2,'Gap from each face to the nearer guide.')
    scalar('WireTensionN',30,'Rough-cut tension, newtons. Top of the 8 to 30 N band for 0.25 mm brass.')
    scalar('DielectricUs',20,'Planning conductivity, microsiemens per centimetre.')
    formula('Tank','Parameters.TableTravel + 80 mm','Tank side.')
    formula('GuideSpan','Parameters.WorkHeight + 2 * Parameters.GuideClearance','Free wire between the guides.')
    section('Tank and tables')
    box('Tank',0,0,0,'Parameters.Tank','Parameters.Tank','36 mm',navy)
    box('X table','30 mm','30 mm','36 mm','Parameters.TableTravel','Parameters.TableTravel','10 mm',alloy)
    box('Y table','40 mm','40 mm','46 mm','40 mm','40 mm','8 mm',green)
    cyl('X screw',4,'Parameters.TableTravel','30 mm','20 mm','40 mm',bronze,X)
    cyl('Y screw',4,'Parameters.TableTravel','20 mm','30 mm','48 mm',bronze,Y)
    cyl('X motor',12,'24 mm','Parameters.Tank - 28 mm','20 mm','40 mm',navy,X)
    cyl('Y motor',12,'24 mm','20 mm','Parameters.Tank - 28 mm','48 mm',navy,Y)
    ring('Work blank',21.9,18.45,'Parameters.WorkHeight','60 mm','60 mm','54 mm',bronze)
    box('Work clamp','52 mm','52 mm','54 mm','16 mm','16 mm','6 mm',dark)
    section('Wire path')
    box('Upper arm','48 mm','52 mm','78 mm','36 mm','16 mm','12 mm',dark)
    box('Lower arm','48 mm','52 mm','28 mm','36 mm','16 mm','12 mm',dark)
    cyl('Lower guide',3,'8 mm','60 mm','60 mm','54 mm - Parameters.GuideClearance - 8 mm',gold)
    cyl('Upper guide',3,'8 mm','60 mm','60 mm','54 mm + Parameters.WorkHeight + Parameters.GuideClearance',gold)
    cyl('Lower nozzle',5,'4 mm','60 mm','60 mm','54 mm - Parameters.GuideClearance - 4 mm',ice)
    cyl('Upper nozzle',5,'4 mm','60 mm','60 mm','54 mm + Parameters.WorkHeight + Parameters.GuideClearance',ice)
    cyl('Wire','Parameters.WireDiameter / 2','Parameters.GuideSpan + 16 mm','60 mm','60 mm','54 mm - Parameters.GuideClearance - 8 mm',ice)
    cyl('Supply spool',16,'12 mm','20 mm','20 mm','96 mm',dark,X)
    cyl('Take-up spool',16,'12 mm','Parameters.Tank - 32 mm','20 mm','96 mm',dark,X)
    cyl('Brake pulley',10,'8 mm','36 mm','20 mm','96 mm',bronze,X)
    cyl('Tension pulley',8,'8 mm','52 mm','20 mm','96 mm',gold,X)
    box('Generator','Parameters.Tank + 10 mm','10 mm',0,'40 mm','50 mm','40 mm',navy)
    section('Dielectric')
    cyl('Dielectric pump',14,'28 mm','16 mm','Parameters.Tank - 28 mm','4 mm',green)
    box('Filter','Parameters.Tank - 56 mm','Parameters.Tank - 40 mm','4 mm','28 mm','24 mm','24 mm',ice)
    cyl('Deionizer bottle',16,'50 mm','Parameters.Tank - 24 mm','Parameters.Tank - 24 mm','4 mm',alloy)
    cyl('Conductivity probe',3,'30 mm','Parameters.Tank - 24 mm','20 mm','8 mm',red)

@assembly('29_H0_furnace','H0 air furnace')
def furnace():
    """One air chamber. Age the maraging rings, then austenitize and temper 52100.

    No atmosphere plant on the first furnace. Survey gate plus or minus 10 C.
    """
    dim('ChamberLength',200,'Inside length. Longer than the screw blank.')
    dim('ChamberWidth',120,'Inside width.')
    dim('ChamberHeight',80,'Inside height.')
    dim('FibreWall',40,'Ceramic fibre wall.')
    scalar('AgeCelsius',482,'NASA 18Ni-250 age, 900 F, degrees C. Confirm with the treater.')
    scalar('MaxCelsius',900,'Chamber rating. Covers the 52100 austenitize.')
    scalar('HeaterWatt',2415,'Planning heater power, watts. Twice the fibre loss at 830 C.')
    scalar('UniformityC',10,'First survey gate, plus or minus degrees C.')
    formula('CaseLength','Parameters.ChamberLength + 2 * Parameters.FibreWall','Outer length.')
    formula('CaseWidth','Parameters.ChamberWidth + 2 * Parameters.FibreWall','Outer width.')
    formula('CaseHeight','Parameters.ChamberHeight + 2 * Parameters.FibreWall','Outer height.')
    section('Case and fibre')
    box('Case',0,0,0,'Parameters.CaseLength','Parameters.CaseWidth','Parameters.CaseHeight',navy)
    box('Fibre','8 mm','8 mm','8 mm','Parameters.CaseLength - 16 mm','Parameters.CaseWidth - 16 mm','Parameters.CaseHeight - 16 mm',alloy)
    box('Chamber','Parameters.FibreWall','Parameters.FibreWall','Parameters.FibreWall','Parameters.ChamberLength','Parameters.ChamberWidth','Parameters.ChamberHeight',dark)
    box('Door','Parameters.CaseLength - 16 mm','Parameters.FibreWall','Parameters.FibreWall','16 mm','Parameters.ChamberWidth','Parameters.ChamberHeight',bronze)
    cyl('Door hinge',4,'Parameters.ChamberHeight','Parameters.CaseLength - 8 mm','Parameters.FibreWall','Parameters.FibreWall',gold)
    section('Heat and sense')
    cyl('Heater left',6,'Parameters.ChamberLength','Parameters.FibreWall','Parameters.FibreWall - 12 mm','Parameters.FibreWall + Parameters.ChamberHeight / 2',bronze,X)
    cyl('Heater right',6,'Parameters.ChamberLength','Parameters.FibreWall','Parameters.CaseWidth - Parameters.FibreWall + 12 mm','Parameters.FibreWall + Parameters.ChamberHeight / 2',bronze,X)
    cyl('Heater floor',6,'Parameters.ChamberWidth - 16 mm','Parameters.FibreWall + 8 mm','Parameters.FibreWall + 8 mm','Parameters.FibreWall - 8 mm',bronze,Y)
    box('Hearth','Parameters.FibreWall + 8 mm','Parameters.FibreWall + 8 mm','Parameters.FibreWall','Parameters.ChamberLength - 16 mm','Parameters.ChamberWidth - 16 mm','8 mm',alloy)
    box('Age plate','Parameters.FibreWall + 20 mm','Parameters.FibreWall + 20 mm','Parameters.FibreWall + 8 mm','120 mm','70 mm','6 mm',bronze)
    cyl('Control thermocouple',2,'36 mm','Parameters.CaseLength / 2','Parameters.CaseWidth / 2','Parameters.CaseHeight - 8 mm',gold)
    cyl('Survey thermocouple',2,'36 mm','Parameters.FibreWall + 24 mm','Parameters.CaseWidth / 2','Parameters.CaseHeight - 8 mm',red)
    cyl('Overtemp thermocouple',2,'28 mm','Parameters.CaseLength - Parameters.FibreWall - 24 mm','Parameters.CaseWidth / 2','Parameters.CaseHeight - 8 mm',dark)
    box('Controller','20 mm','Parameters.CaseWidth + 8 mm',0,'56 mm','28 mm','40 mm',green)

@assembly('30_P0_board','P0 board cell')
def board_cell():
    """One copper layer. Expose, etch, rinse, drill, place by hand, reflow."""
    dim('BoardDiameter',42,'Drive board diameter.')
    dim('BenchLength',420,'Cell length.')
    section('Expose and etch')
    box('Bench',0,0,'-20 mm','Parameters.BenchLength','160 mm','20 mm',navy)
    box('Exposure frame','16 mm','30 mm',0,'70 mm','70 mm','8 mm',dark)
    ring('Board blank','Parameters.BoardDiameter / 2',4,1.6,'51 mm','65 mm','8 mm',green)
    box('Artwork','20 mm','34 mm','10 mm','62 mm','62 mm','1 mm',ice)
    box('UV lamp','24 mm','38 mm','40 mm','54 mm','54 mm','10 mm',gold)
    box('Etch tray','110 mm','28 mm',0,'80 mm','80 mm','16 mm',ice)
    box('Rinse tray','110 mm','110 mm',0,'70 mm','40 mm','16 mm',alloy)
    section('Drill and reflow')
    box('Drill column','220 mm','50 mm',0,'24 mm','24 mm','90 mm',dark)
    cyl('Drill motor',14,'28 mm','232 mm','62 mm','90 mm',navy)
    cyl('Drill spindle',6,'28 mm','232 mm','62 mm','70 mm',alloy)
    cyl('Drill',0.4,'12 mm','232 mm','62 mm','58 mm',gold)
    box('Drill fixture','210 mm','40 mm',0,'50 mm','44 mm','8 mm',bronze)
    box('Reflow plate','280 mm','30 mm',0,'90 mm','90 mm','8 mm',bronze)
    box('Reflow heater','290 mm','40 mm','-8 mm','70 mm','70 mm','8 mm',red)
    box('Placement tray','360 mm','40 mm',0,'40 mm','50 mm','8 mm',green)

@assembly('31_Q0_quench','Q0 oil quench tank')
def quench():
    """Agitated oil at 60 C. The 52100 parts leave H0, enter this tank, then return to H0 to temper."""
    dim('TankLength',260,'Longer than the screw blank.')
    dim('TankWidth',140,'Tank width.')
    dim('TankHeight',120,'Tank height.')
    dim('ScrewBlank',145,'Screw blank length.')
    scalar('OilCelsius',60,'Starting oil temperature, degrees C. Stay at or below 150 C.')
    scalar('AgitationMps',0.75,'Planning oil speed past the parts, metres per second.')
    formula('OilDepth','Parameters.TankHeight - 20 mm','Oil depth.')
    section('Tank')
    box('Tank',0,0,0,'Parameters.TankLength','Parameters.TankWidth','Parameters.TankHeight',navy)
    box('Oil','8 mm','8 mm','8 mm','Parameters.TankLength - 16 mm','Parameters.TankWidth - 16 mm','Parameters.OilDepth',ice)
    box('Basket','40 mm','30 mm','36 mm','Parameters.TankLength - 100 mm','Parameters.TankWidth - 60 mm','6 mm',alloy)
    box('Basket handle','40 mm','Parameters.TankWidth / 2 - 4 mm','42 mm','8 mm','8 mm','50 mm',dark)
    cyl('Screw blank',8,'Parameters.ScrewBlank','50 mm','Parameters.TankWidth / 2','48 mm',bronze,X)
    cyl('Roller blank',2,'25 mm','70 mm','Parameters.TankWidth / 2 + 16 mm','46 mm',gold,X)
    box('Baffle','Parameters.TankLength - 50 mm','16 mm','16 mm','8 mm','Parameters.TankWidth - 32 mm','70 mm',dark)
    section('Heat and agitation')
    cyl('Oil heater',6,'80 mm','20 mm','20 mm','20 mm',red,X)
    cyl('Thermocouple',2,'50 mm','20 mm','Parameters.TankWidth - 20 mm','Parameters.TankHeight - 16 mm',gold)
    cyl('Agitator shaft',5,'70 mm','Parameters.TankLength - 28 mm','Parameters.TankWidth / 2','36 mm',dark)
    cyl('Impeller',18,'6 mm','Parameters.TankLength - 28 mm','Parameters.TankWidth / 2','32 mm',gold)
    cyl('Agitator motor',16,'28 mm','Parameters.TankLength - 28 mm','Parameters.TankWidth / 2','Parameters.TankHeight',navy)
    box('Lid','0 mm','0 mm','Parameters.TankHeight','Parameters.TankLength','Parameters.TankWidth','6 mm',alloy)
    cyl('Drain',6,'16 mm','20 mm','Parameters.TankWidth / 2','0 mm',bronze,-Z)

@assembly('32_D0_board','D0 thermal derate board')
def d0_board():
    """One-layer 42 mm board. Trip temperatures are not a CAD parameter."""
    diameter=dim('BoardDiameter',42,'Board diameter. P0 exposes this blank.')
    thick=dim('BoardThickness',1.6,'Board thickness.')
    hole=dim('MountDrill',2.2,'Mounting hole diameter.')
    formula('BoardRadius','Parameters.BoardDiameter / 2','Board radius.')
    formula('MountRadius','Parameters.BoardDiameter / 2 - 4.2 mm','Mounting hole circle radius.')
    section('Board')
    board=ring('D0 board','Parameters.BoardRadius',0,thick,0,0,0,green,holes=bolt_x(4,P('MountRadius'),hole+' / 2',45))
    section('Parts')
    dim('HeaderOffset',12,'Distance from the board centre to each header.')
    box('ATtiny85',-4.5,-3.5,thick,9,7,3.5,dark)
    box('Gear thermistor header',-6,P('HeaderOffset'),thick,12,4,6,gold)
    box('Supply header',-6,'-Parameters.HeaderOffset - 4 mm',thick,12,4,6,gold)
    box('Status LED','Parameters.BoardRadius * 0.38','-Parameters.BoardRadius / 3',thick,3,2,1.5,red)
    sheet('D0 board',board)

def motor_envelope(prefix,torque_nm,speed_note):
    rotor=dim('RotorDiameter',33.22,'Planning rotor diameter from the continuous torque and the assumed shear.')
    formula('StackLength','Parameters.RotorDiameter','Stack length equals the rotor diameter.')
    formula('HousingDiameter','Parameters.RotorDiameter * 1.8','Planning housing diameter.')
    formula('HousingLength','Parameters.StackLength + 20 mm','Housing length, stack plus end allowance.')
    shaft=dim('ShaftDiameter',8,'Shaft diameter. Match the driven bore.')
    gap=dim('AirGap',0.5,'Radial air gap between rotor and stator.')
    wall=dim('HousingWall',3,'Housing wall.')
    section(prefix)
    ring('Housing','Parameters.HousingDiameter / 2','Parameters.HousingDiameter / 2 - '+wall,'Parameters.HousingLength',0,0,0,navy)
    stator=ring('Stator','Parameters.HousingDiameter / 2 - '+wall,'Parameters.RotorDiameter / 2 + '+gap,'Parameters.StackLength',0,0,10,bronze)
    rotor_body=ring('Rotor','Parameters.RotorDiameter / 2',shaft+' / 2','Parameters.StackLength',0,0,10,dark)
    cyl('Shaft','Parameters.ShaftDiameter / 2','Parameters.HousingLength + 12 mm',0,0,-6,alloy)
    box('Terminal box', 'Parameters.HousingDiameter / 2', -8, 8, 12, 16, 10, gold)
    sheet(speed_note,stator,rotor_body)

@assembly('33_SW_motor_envelope','SW-R0 motor envelope')
def sw_motor():
    motor_envelope('SW-R0 bought-motor duty and induction envelope',0.46,'SW motor envelope')

@assembly('34_PRS_motor_envelope','PRS-R0 motor envelope')
def prs_motor():
    dim('RotorDiameter',72.98,'Planning rotor diameter from the continuous screw duty and the assumed shear.')
    formula('StackLength','Parameters.RotorDiameter','Stack length equals the rotor diameter.')
    formula('HousingDiameter','Parameters.RotorDiameter * 1.8','Planning housing diameter.')
    formula('HousingLength','Parameters.StackLength + 20 mm','Housing length, stack plus end allowance.')
    dim('ShaftDiameter',12,'Shaft diameter. Match the screw coupling.')
    dim('AirGap',0.6,'Radial air gap between rotor and stator.')
    dim('HousingWall',4,'Housing wall.')
    section('PRS-R0 motor envelope')
    ring('Housing','Parameters.HousingDiameter / 2','Parameters.HousingDiameter / 2 - Parameters.HousingWall','Parameters.HousingLength',0,0,0,navy)
    ring('Stator','Parameters.HousingDiameter / 2 - Parameters.HousingWall','Parameters.RotorDiameter / 2 + Parameters.AirGap','Parameters.StackLength',0,0,10,bronze)
    ring('Rotor','Parameters.RotorDiameter / 2','Parameters.ShaftDiameter / 2','Parameters.StackLength',0,0,10,dark)
    cyl('Shaft','Parameters.ShaftDiameter / 2','Parameters.HousingLength + 16 mm',0,0,-8,alloy)
    box('Terminal box','Parameters.HousingDiameter / 2',-10,10,16,20,12,gold)

@assembly('35_SW_R0_first_article','SW-R0 first article')
def first_article():
    wave()
    section('Bought motor envelope')
    dim('MotorHousingDiameter',59.79,'Planning housing, 1.8 times the 33.22 mm rotor. Replace with the delivered motor diameter after it is measured.')
    dim('MotorHousingLength',53.22,'Planning housing length.')
    ring('Motor housing','Parameters.MotorHousingDiameter / 2','Parameters.ShaftRadius','Parameters.MotorHousingLength',0,0,'-Parameters.MotorHousingLength',navy)
    section('D0 board')
    dim('BoardDiameter',42,'D0 board diameter.')
    dim('MountDrill',2.2,'D0 mounting hole diameter.')
    formula('MountRadius','Parameters.BoardDiameter / 2 - 4.2 mm','D0 mounting hole circle radius.')
    ring('D0 board','Parameters.BoardDiameter / 2',6,1.6,0,0,'-Parameters.MotorHousingLength - 4 mm',green,holes=bolt_x(4,P('MountRadius'),'Parameters.MountDrill / 2',45))

@assembly('36_PRS_R0_first_article','PRS-R0 first article')
def prs_first_article():
    prs()
    section('Bought motor envelope')
    dim('MotorHousingDiameter',131.36,'Planning housing, 1.8 times the 72.98 mm rotor. Replace with the delivered motor diameter after it is measured.')
    dim('MotorHousingLength',92.98,'Planning housing length.')
    ring('Motor housing','Parameters.MotorHousingDiameter / 2','Parameters.JournalRadius','Parameters.MotorHousingLength',0,0,'-Parameters.MotorHousingLength',navy)
    section('D0 board')
    dim('BoardDiameter',42,'D0 board diameter.')
    ring('D0 board','Parameters.BoardDiameter / 2',6,1.6,0,0,'-Parameters.MotorHousingLength - 4 mm',green,holes=bolt(4,16.8,1.1,45))

def link(label,x,y,z,length,width,height,angle,color):
    """A bar that starts on the point (x, y) and runs along the angle."""
    ox=f'({x}) + ({width}) / 2 * sin({angle})'
    oy=f'({y}) - ({width}) / 2 * cos({angle})'
    return box(label,ox,oy,z,length,width,height,color,angle)

def rotary_module_parameters():
    c=lambda k,d: catalog('modules.'+k,d)
    dim('HousingWall',c('housing_wall_mm',4),'Module housing wall.')
    dim('AdapterThickness',c('adapter_mm',6),'Motor adapter thickness.')
    dim('OutputTubeLength',c('output_tube_length_mm',16),'Output tube length past the teeth.')
    dim('OutputTubeWall',c('output_tube_wall_mm',2),'Output tube wall.')
    dim('OutputBearingSection',c('output_bearing_section_mm',6),'Radial section of the output bearing.')
    dim('OutputBearingWidth',c('output_bearing_width_mm',10),'Output bearing width.')
    dim('OutputFlange',c('output_flange_mm',5),'Output flange thickness.')
    dim('MotorHousingDiameter',c('sw_motor_diameter_mm',59.79),'Planning motor housing diameter.')
    dim('MotorHousingLength',c('sw_motor_length_mm',53.22),'Planning motor housing length.')
    dim('FlangeDrill',3.4,'M3 clearance on the output flange.')
    dim('DowelDiameter',4,'Output flange dowel diameter.')
    formula('OutputTubeInner','Parameters.FlexRoot','Output tube bore, sleeved over the flexspline neck.')
    formula('OutputTubeOuter','Parameters.OutputTubeInner + Parameters.OutputTubeWall','Output tube outer radius.')
    formula('OutputBearingOuter','Parameters.OutputTubeOuter + Parameters.OutputBearingSection','Output bearing outer radius.')
    formula('HousingInner','max(Parameters.CircBlank; Parameters.OutputBearingOuter)','Housing bore radius.')
    formula('HousingOuter','Parameters.HousingInner + Parameters.HousingWall','Housing outer radius.')
    formula('HousingLength','Parameters.FaceWidth + Parameters.OutputTubeLength','Housing length.')
    formula('MotorRadius','Parameters.MotorHousingDiameter / 2','Motor housing radius.')
    formula('AdapterRadius','max(Parameters.MotorRadius; Parameters.HousingOuter)','Adapter outer radius.')
    formula('MotorStart','-Parameters.AdapterThickness - Parameters.MotorHousingLength','Rear face of the motor.')
    formula('FlangeRadius','Parameters.OutputTubeOuter + 2 mm','Output flange outer radius.')
    formula('FlangeBoltRadius','Parameters.OutputTubeOuter - 3 mm','Output flange bolt circle radius.')

def rotary_module_body():
    section('Housing and adapter')
    housing=ring('Module housing',P('HousingOuter'),P('HousingInner'),P('HousingLength'),0,0,0,alloy)
    ring('Spline seat',P('HousingInner'),P('CircBlank'),P('FaceWidth'),0,0,0,dark)
    adapter=ring('Motor adapter',P('AdapterRadius'),'Parameters.ShaftRadius + 4 mm',P('AdapterThickness'),0,0,'-Parameters.AdapterThickness',navy,
                 holes=bolt_x(6,'Parameters.AdapterRadius - 3 mm','1.7 mm'))
    ring('Input bearing','Parameters.ShaftRadius + 4 mm',P('ShaftRadius'),P('AdapterThickness'),0,0,'-Parameters.AdapterThickness',gold)
    section('Input and output')
    cyl('Input shaft',P('ShaftRadius'),'Parameters.FaceWidth + Parameters.AdapterThickness + 10 mm',0,0,'-Parameters.AdapterThickness - 10 mm',dark)
    tube=ring('Output tube',P('OutputTubeOuter'),P('OutputTubeInner'),P('OutputTubeLength'),0,0,P('FaceWidth'),bronze)
    ring('Output bearing',P('OutputBearingOuter'),P('OutputTubeOuter'),P('OutputBearingWidth'),0,0,
         'Parameters.HousingLength - Parameters.OutputBearingWidth',gold)
    ring('Bearing shoulder',P('HousingInner'),'Parameters.OutputTubeOuter + 1 mm','2 mm',0,0,
         'Parameters.HousingLength - Parameters.OutputBearingWidth - 2 mm',dark)
    flange=ring('Output flange',P('FlangeRadius'),'6 mm',P('OutputFlange'),0,0,P('HousingLength'),alloy,
                holes=bolt_x(6,P('FlangeBoltRadius'),'Parameters.FlangeDrill / 2')+bolt_x(3,P('FlangeBoltRadius'),'Parameters.DowelDiameter / 2',30))
    section('Motor and D0')
    ring('Motor housing',P('MotorRadius'),P('ShaftRadius'),P('MotorHousingLength'),0,0,P('MotorStart'),navy)
    dim('BoardDiameter',42,'D0 board diameter.')
    dim('MountDrill',2.2,'D0 mounting hole diameter.')
    formula('MountRadius','Parameters.BoardDiameter / 2 - 4.2 mm','D0 mounting hole circle radius.')
    ring('D0 board','Parameters.BoardDiameter / 2','6 mm','1.6 mm',0,0,'Parameters.MotorStart - 4 mm',green,
         holes=bolt_x(4,P('MountRadius'),'Parameters.MountDrill / 2',45))
    ring('Rear cover',P('MotorRadius'),'8 mm','3 mm',0,0,'Parameters.MotorStart - 9 mm',dark)
    return housing,adapter,tube,flange

@assembly('37_SW_M0_module','SW-M0 rotary actuator module')
def sw_m0():
    wave()
    rotary_module_parameters()
    housing,adapter,tube,flange=rotary_module_body()
    sheet('Module housing',housing)
    sheet('Output flange',flange)
    sheet('Motor adapter',adapter)

@assembly('38_SW_M0_parts','SW-M0 machined parts')
def sw_m0_parts():
    dim('CircBlank',catalog('sw.circ_outer_radius',21.9),'Circular spline outer radius.')
    dim('FlexRoot',catalog('sw.flex_root_radius',17.55),'Flexspline root radius.')
    dim('FaceWidth',catalog('sw.face_mm',8),'Tooth face width.')
    dim('ShaftRadius',catalog('sw.shaft_diameter_mm',8)/2,'Input shaft radius.')
    rotary_module_parameters()
    gap=dim('LayoutPitch',80,'Spacing between parts on the layout.')
    section('Turned parts')
    h=ring('Module housing',P('HousingOuter'),P('HousingInner'),P('HousingLength'),0,0,0,alloy)
    a=ring('Motor adapter',P('AdapterRadius'),'Parameters.ShaftRadius + 4 mm',P('AdapterThickness'),gap,0,0,navy,
           holes=bolt_x(6,'Parameters.AdapterRadius - 3 mm','1.7 mm'))
    t=ring('Output tube',P('OutputTubeOuter'),P('OutputTubeInner'),P('OutputTubeLength'),'2 * '+gap,0,0,bronze)
    f=ring('Output flange',P('FlangeRadius'),'6 mm',P('OutputFlange'),0,gap,0,alloy,
           holes=bolt_x(6,P('FlangeBoltRadius'),'Parameters.FlangeDrill / 2')+bolt_x(3,P('FlangeBoltRadius'),'Parameters.DowelDiameter / 2',30))
    s=cyl('Input shaft',P('ShaftRadius'),'Parameters.FaceWidth + Parameters.AdapterThickness + 10 mm',gap,gap,0,dark)
    ring('Bearing shoulder',P('HousingInner'),'Parameters.OutputTubeOuter + 1 mm','2 mm','2 * '+gap,gap,0,dark)
    sheet('Housing',h); sheet('Adapter',a); sheet('Output tube',t); sheet('Flange',f); sheet('Input shaft',s)

def linear_module_parameters():
    c=lambda k,d: catalog('modules.'+k,d)
    dim('TubeWall',c('tube_wall_mm',3),'Body tube wall.')
    dim('RodWall',c('rod_wall_mm',3),'Output rod wall.')
    dim('ThrustWidth',c('thrust_width_mm',20),'Thrust bearing pair width.')
    dim('ThrustDiameter',c('thrust_od_mm',42),'Thrust bearing pair outside diameter.')
    dim('EndCap',c('end_cap_mm',8),'End cap thickness.')
    dim('KeyWidth',c('key_width_mm',6),'Anti-rotation key width.')
    dim('KeyLength',c('key_length_mm',16),'Anti-rotation key length.')
    dim('ReductionLength',c('reduction_length_mm',20),'Length of the 3:1 reduction stage.')
    dim('MotorHousingDiameter',c('prs_motor_diameter_mm',92.65),'Planning motor housing diameter with the 3:1 reduction.')
    dim('MotorHousingLength',c('prs_motor_length_mm',71.47),'Planning motor housing length.')
    scalar('Extension',0.3,'Share of the stroke extended in this view, 0 to 1.')
    formula('FlangeOuter','Parameters.NutOuterRadius + Parameters.NutFlangeExtra','Nut flange outer radius.')
    formula('RodOuter','Parameters.NutOuterRadius','Output rod outer radius.')
    formula('RodInner','Parameters.RodOuter - Parameters.RodWall','Output rod inner radius.')
    formula('TubeInner','Parameters.FlangeOuter + 1 mm','Body tube bore radius.')
    formula('TubeOuter','Parameters.TubeInner + Parameters.TubeWall','Body tube outer radius.')
    formula('RodLength','Parameters.ThreadLength + 30 mm','Output rod length.')
    formula('TubeLength','Parameters.ThreadLength + 36 mm','Body tube length.')
    formula('NutStart','Parameters.JournalLength + 8 mm + Parameters.Stroke * Parameters.Extension','Nut position.')
    formula('RodStart','Parameters.NutStart + Parameters.Engagement + Parameters.RollerJournal','Start of the output rod.')
    formula('RodEnd','Parameters.RodStart + Parameters.RodLength','End of the output rod.')
    formula('ThrustStart','-Parameters.ThrustWidth','Rear of the thrust pair.')
    formula('ReductionStart','Parameters.ThrustStart - Parameters.EndCap - Parameters.ReductionLength','Rear of the reduction stage.')
    formula('MotorStart','Parameters.ReductionStart - Parameters.MotorHousingLength','Rear of the motor.')
    formula('MotorRadius','Parameters.MotorHousingDiameter / 2','Motor housing radius.')

@assembly('39_PRS_M0_module','PRS-M0 linear actuator module')
def prs_m0():
    """Module layout. The threaded set itself is 06_Linear_roller."""
    pitch,pitch_value,trunc,trunc_value,radius,radius_value,engagement,journal,gear_face,count=prs_parameters()
    linear_module_parameters()
    section('Screw set, pitch representation')
    cyl('Screw pitch cylinder',P('ScrewPitchRadius'),P('ThreadLength'),0,0,journal,alloy)
    helix('Lead trace','Parameters.ScrewPitchRadius + 0.01 mm',P('Lead'),P('ThreadLength'),0,0,journal)
    cyl('Drive journal',P('JournalRadius'),'Parameters.JournalLength + Parameters.ThrustWidth + Parameters.EndCap',0,0,
        'Parameters.ThrustStart - Parameters.EndCap',dark)
    cyl('Tail journal',P('JournalRadius'),P('JournalLength'),0,0,'Parameters.JournalLength + Parameters.ThreadLength',dark)
    ring('Nut body',P('NutOuterRadius'),P('NutPitchRadius'),engagement,0,0,P('NutStart'),navy)
    ring('Nut flange',P('FlangeOuter'),P('NutPitchRadius'),P('NutFlange'),0,0,'Parameters.NutStart - Parameters.NutFlange',alloy)
    for i in range(count):
        a=f'{i} * 360 deg / Parameters.RollerCount'
        cyl(f'Roller {i+1} pitch body',P('RollerPitchRadius'),engagement,f'Parameters.OrbitRadius * cos({a})',f'Parameters.OrbitRadius * sin({a})',P('NutStart'),green)
    section('Body and rod')
    body=ring('Body tube',P('TubeOuter'),P('TubeInner'),P('TubeLength'),0,0,0,alloy,arc=270)
    rod=ring('Output rod',P('RodOuter'),P('RodInner'),P('RodLength'),0,0,P('RodStart'),bronze)
    ring('Rod adapter',P('RodOuter'),'Parameters.ScrewPitchRadius + 1 mm',P('RollerJournal'),0,0,'Parameters.NutStart + Parameters.Engagement',dark)
    box('Anti-rotation key','Parameters.NutOuterRadius','-Parameters.KeyWidth / 2',P('NutStart'),'Parameters.TubeInner - Parameters.NutOuterRadius',P('KeyWidth'),P('KeyLength'),gold)
    cap=ring('Front cap',P('TubeOuter'),'Parameters.RodOuter + 1 mm',P('EndCap'),0,0,P('TubeLength'),dark)
    ring('Rod guide','Parameters.RodOuter + 1 mm',P('RodOuter'),P('EndCap'),0,0,P('TubeLength'),gold)
    cyl('Rod end',P('RodOuter'),'12 mm',0,0,P('RodEnd'),dark)
    ring('Rod eye','Parameters.RodOuter * 0.8','Parameters.RodOuter * 0.35','Parameters.RodOuter',
         '-Parameters.RodOuter / 2',0,'Parameters.RodEnd + 12 mm + Parameters.RodOuter * 0.8',alloy,X)
    section('Thrust and drive')
    housing=ring('Thrust housing',P('TubeOuter'),'Parameters.ThrustDiameter / 2',P('ThrustWidth'),0,0,P('ThrustStart'),navy)
    ring('Thrust bearing pair','Parameters.ThrustDiameter / 2',P('JournalRadius'),P('ThrustWidth'),0,0,P('ThrustStart'),gold)
    ring('Rear cap',P('TubeOuter'),'Parameters.JournalRadius + 1 mm',P('EndCap'),0,0,'Parameters.ThrustStart - Parameters.EndCap',dark)
    cyl('Reduction stage',P('TubeOuter'),P('ReductionLength'),0,0,P('ReductionStart'),green)
    cyl('Motor housing',P('MotorRadius'),P('MotorHousingLength'),0,0,P('MotorStart'),navy)
    ring('Rear clevis','Parameters.RodOuter * 0.8','Parameters.RodOuter * 0.35','Parameters.RodOuter',
         '-Parameters.RodOuter / 2',0,'Parameters.MotorStart - Parameters.RodOuter * 0.8',alloy,X)
    sheet('Body tube',body); sheet('Output rod',rod); sheet('Thrust housing',housing); sheet('Front cap',cap)

@assembly('40_SW_R1_sensing','SW-R1 dual encoder sensing')
def sw_r1():
    wave()
    section('Sensing element')
    dim('ElementRadius',18,'Mean radius of the sensing tube.')
    dim('ElementWall',0.3,'Wall of the sensing tube.')
    dim('ElementLength',60,'Length of the sensing tube.')
    formula('ElementOuter','Parameters.ElementRadius + Parameters.ElementWall / 2','Sensing tube outer radius.')
    formula('ElementInner','Parameters.ElementRadius - Parameters.ElementWall / 2','Sensing tube inner radius.')
    formula('ElementStart','2 * Parameters.FaceWidth + 3 mm','Start of the sensing tube.')
    formula('ElementEnd','Parameters.ElementStart + Parameters.ElementLength','End of the sensing tube.')
    ring('Neck coupling','Parameters.ElementOuter + 1 mm',P('FlexBore'),'3 mm',0,0,'2 * Parameters.FaceWidth',dark)
    el=ring('Sensing tube',P('ElementOuter'),P('ElementInner'),P('ElementLength'),0,0,P('ElementStart'),ice)
    ring('Output flange','Parameters.ElementOuter + 6 mm','8 mm','5 mm',0,0,P('ElementEnd'),alloy,
         holes=bolt_x(6,'Parameters.ElementOuter + 3 mm','1.7 mm'))
    section('Encoders')
    dim('EncoderSection',4,'Radial section of each encoder ring.')
    dim('EncoderWidth',6,'Encoder ring width.')
    ring('Output encoder rotor','Parameters.ElementOuter + 6 mm + Parameters.EncoderSection','Parameters.ElementOuter + 6 mm',P('EncoderWidth'),0,0,P('ElementEnd'),gold)
    ring('Output encoder stator','Parameters.ElementOuter + 12 mm + Parameters.EncoderSection','Parameters.ElementOuter + 6.5 mm + Parameters.EncoderSection',P('EncoderWidth'),0,0,P('ElementEnd'),green)
    dim('InputLength',40,'Input shaft length behind the cam.')
    cyl('Input shaft',P('ShaftRadius'),'Parameters.InputLength + Parameters.FaceWidth',0,0,'-Parameters.InputLength',dark)
    ring('Motor encoder','Parameters.ShaftRadius + 8 mm',P('ShaftRadius'),P('EncoderWidth'),0,0,'-Parameters.InputLength',green)
    ring('Housing','Parameters.ElementOuter + 16 mm + Parameters.EncoderSection','Parameters.ElementOuter + 12 mm + Parameters.EncoderSection',
         'Parameters.ElementEnd + Parameters.EncoderWidth',0,0,0,navy,arc=270)
    sheet('Sensing tube',el)

def motor_internals(rotor_mm,shaft_mm,label):
    dim('RotorDiameter',rotor_mm,'Rotor diameter of the ferrite candidate.')
    formula('StackLength','Parameters.RotorDiameter','Stack length.')
    dim('AirGap',0.5,'Radial air gap.')
    scalar('StatorRatio',1.7,'Stator outside diameter over rotor diameter.')
    dim('ShaftDiameter',shaft_mm,'Shaft diameter.')
    dim('MagnetDepth',3,'Radial depth of each ferrite magnet.')
    integer('Slots',12,'Stator slots. Copy a slot to add one.')
    integer('Poles',8,'Rotor poles. Copy a magnet to add one.')
    formula('StatorInner','Parameters.RotorDiameter / 2 + Parameters.AirGap','Stator bore radius.')
    formula('StatorOuter','Parameters.RotorDiameter * Parameters.StatorRatio / 2','Stator outer radius.')
    formula('SlotRadius','(Parameters.StatorInner + Parameters.StatorOuter) / 2','Slot centre radius.')
    formula('SlotSize','(Parameters.StatorOuter - Parameters.StatorInner) * 0.28','Slot radius.')
    formula('MagnetRadius','Parameters.RotorDiameter / 2 - Parameters.MagnetDepth / 2','Magnet centre radius.')
    section(label)
    slots=bolt_x(12,P('SlotRadius'),P('SlotSize'))
    st=ring('Stator lamination stack',P('StatorOuter'),P('StatorInner'),P('StackLength'),0,0,0,dark,holes=slots)
    for i,(x,y,r) in enumerate(slots):
        cyl(f'Coil {i+1}','Parameters.SlotSize * 0.85','Parameters.StackLength + 8 mm',x,y,'-4 mm',bronze)
    magnets=bolt_x(8,P('MagnetRadius'),'Parameters.MagnetDepth / 2',22.5)
    ro=ring('Rotor core',P('RotorDiameter')+' / 2','Parameters.ShaftDiameter / 2',P('StackLength'),0,0,0,alloy,holes=magnets)
    for i,(x,y,r) in enumerate(magnets):
        cyl(f'Ferrite magnet {i+1}',r,P('StackLength'),x,y,0,red if i%2 else ice)
    cyl('Shaft','Parameters.ShaftDiameter / 2','Parameters.StackLength + 30 mm',0,0,'-15 mm',navy)
    sheet('Stator',st); sheet('Rotor',ro)

@assembly('41_SW_ferrite_motor','SW-M0 ferrite motor candidate')
def sw_ferrite():
    motor_internals(30.84,8,'Ferrite PM candidate')

@assembly('42_PRS_ferrite_motor','PRS-M0 ferrite motor candidate')
def prs_ferrite():
    motor_internals(47.78,12,'Ferrite PM candidate')

@assembly('43_Drive_enclosure','Motor drive enclosure')
def drive_enclosure():
    dim('Length',70,'Enclosure length.')
    dim('Width',50,'Enclosure width.')
    dim('Height',18,'Enclosure height.')
    dim('Wall',2,'Enclosure wall.')
    integer('Fins',8,'Cooling fins. Copy a fin to add one.')
    dim('FinHeight',6,'Fin height.')
    section('Enclosure')
    base=box('Base',0,0,0,P('Length'),P('Width'),P('Wall'),navy)
    box('Side left',0,0,P('Wall'),P('Length'),P('Wall'),'Parameters.Height - Parameters.Wall',navy)
    box('Side right',0,'Parameters.Width - Parameters.Wall',P('Wall'),P('Length'),P('Wall'),'Parameters.Height - Parameters.Wall',navy)
    box('End front',0,P('Wall'),P('Wall'),P('Wall'),'Parameters.Width - 2 * Parameters.Wall','Parameters.Height - Parameters.Wall',navy)
    box('End rear','Parameters.Length - Parameters.Wall',P('Wall'),P('Wall'),P('Wall'),'Parameters.Width - 2 * Parameters.Wall','Parameters.Height - Parameters.Wall',navy)
    for i in range(8):
        box(f'Fin {i+1}',0,f'{i} * Parameters.Width / Parameters.Fins','-Parameters.FinHeight',P('Length'),'1.5 mm',P('FinHeight'),alloy)
    section('Board')
    box('Drive PCB','Parameters.Wall + 2 mm','Parameters.Wall + 2 mm','Parameters.Wall + 3 mm','Parameters.Length - 2 * Parameters.Wall - 4 mm','Parameters.Width - 2 * Parameters.Wall - 4 mm','1.6 mm',green)
    for i in range(6):
        box(f'Switch {i+1}',f'8 mm + {i%3} * Parameters.Length / 6',f'8 mm + {i//3} * Parameters.Width / 3','Parameters.Wall + 4.6 mm','6 mm','5 mm','1.5 mm',dark)
    for i in range(2):
        cyl(f'Bus capacitor {i+1}','Parameters.Width / 10','Parameters.Height - 8 mm','Parameters.Length * 0.78',f'Parameters.Width * {0.32+0.36*i}','Parameters.Wall + 4.6 mm',gold)
    box('Controller','Parameters.Length * 0.55','Parameters.Width * 0.4','Parameters.Wall + 4.6 mm','8 mm','8 mm','1.5 mm',dark)
    box('Power connector','-6 mm','Parameters.Width / 2 - 6 mm','Parameters.Wall + 4 mm','6 mm','12 mm','8 mm',red)
    sheet('Base',base)

@assembly('44_Two_joint_arm','Two joint arm with SW-M0')
def two_joint_arm():
    c=lambda k,d: catalog('modules.'+k,d)
    dim('UpperLink',c('arm_link_mm',300),'Shoulder to elbow.')
    dim('ForeLink',c('arm_link_mm',300),'Elbow to payload.')
    dim('ModuleDiameter',c('sw_motor_diameter_mm',59.79),'SW-M0 outside diameter.')
    dim('ModuleLength',88.2,'SW-M0 length.')
    dim('LinkSection',30,'Link section.')
    dim('BaseHeight',200,'Height of the shoulder axis above the floor.')
    angle_dim('ShoulderAngle',30,'Shoulder angle above horizontal.')
    angle_dim('ElbowAngle',-60,'Elbow angle relative to the upper link.')
    formula('ModuleRadius','Parameters.ModuleDiameter / 2','Module radius.')
    formula('ElbowX','Parameters.UpperLink * cos(Parameters.ShoulderAngle)','Elbow position along X.')
    formula('ElbowZ','Parameters.BaseHeight + Parameters.UpperLink * sin(Parameters.ShoulderAngle)','Elbow height.')
    formula('TipX','Parameters.ElbowX + Parameters.ForeLink * cos(Parameters.ShoulderAngle + Parameters.ElbowAngle)','Payload position along X.')
    formula('TipZ','Parameters.ElbowZ + Parameters.ForeLink * sin(Parameters.ShoulderAngle + Parameters.ElbowAngle)','Payload height.')
    section('Base')
    box('Base plate','-80 mm','-Parameters.ModuleLength / 2 - 80 mm',0,'160 mm','160 mm','12 mm',navy)
    cyl('Pedestal','Parameters.ModuleRadius * 0.8','Parameters.BaseHeight - 12 mm - Parameters.ModuleRadius',0,'-Parameters.ModuleLength / 2','12 mm',dark)
    section('Joints and links')
    cyl('Shoulder module',P('ModuleRadius'),P('ModuleLength'),0,'-Parameters.ModuleLength',P('BaseHeight'),green,Y)
    upright('Upper link','0 mm','0 mm',P('BaseHeight'),P('UpperLink'),P('LinkSection'),P('ShoulderAngle'),alloy)
    cyl('Elbow module',P('ModuleRadius'),P('ModuleLength'),P('ElbowX'),P('LinkSection'),P('ElbowZ'),green,Y)
    upright('Fore link',P('ElbowX'),'Parameters.LinkSection + Parameters.ModuleLength',P('ElbowZ'),P('ForeLink'),P('LinkSection'),'Parameters.ShoulderAngle + Parameters.ElbowAngle',alloy)
    cyl('Payload envelope','Parameters.LinkSection',P('LinkSection'),P('TipX'),'2 * Parameters.LinkSection + Parameters.ModuleLength',P('TipZ'),gold,Y)

def upright(label,x,y,z,length,side,angle,color):
    """A bar in the vertical XZ plane, rising by the angle."""
    obj=node('Part::Box',label)
    drive(obj,'Length',length); drive(obj,'Width',side); drive(obj,'Height',side)
    obj.Placement=App.Placement(V(0,0,0),App.Rotation(V(0,-1,0),1))
    obj.setExpression('Placement.Rotation.Angle',angle)
    obj.setExpression('Placement.Base.x',f'({x}) + ({side}) / 2 * sin({angle})')
    obj.setExpression('Placement.Base.y',y)
    obj.setExpression('Placement.Base.z',f'({z}) - ({side}) / 2 * cos({angle})')
    return show(obj,color)

@assembly('45_Knee_linkage','Knee linkage with PRS-M0')
def knee_linkage():
    c=lambda k,d: catalog('modules.'+k,d)
    dim('Lever',c('knee_lever_mm',40),'Lever from the joint to the rod eye.')
    dim('Anchor',c('knee_anchor_mm',250),'Distance from the joint to the actuator anchor.')
    angle_dim('KneeAngle',0,'Knee angle. Zero puts the lever perpendicular to the thigh.')
    dim('ThighLength',320,'Thigh length.')
    dim('ShankLength',300,'Shank length.')
    dim('LinkSection',30,'Link section.')
    dim('BodyDiameter',52.4,'PRS-M0 body diameter.')
    formula('TipX','Parameters.Lever * sin(Parameters.KneeAngle)','Rod eye X.')
    formula('TipY','Parameters.Lever * cos(Parameters.KneeAngle)','Rod eye Y.')
    formula('ActuatorLength','sqrt((Parameters.TipX + Parameters.Anchor) ^ 2 + Parameters.TipY ^ 2)','Pin to pin length of the actuator.')
    formula('ActuatorAngle','atan2(Parameters.TipY; Parameters.TipX + Parameters.Anchor)','Actuator angle.','App::PropertyAngle')
    section('Links')
    box('Thigh','-Parameters.ThighLength','-Parameters.LinkSection / 2',0,P('ThighLength'),P('LinkSection'),P('LinkSection'),alloy)
    cyl('Knee pivot','Parameters.LinkSection * 0.6','Parameters.LinkSection + 10 mm',0,0,'-5 mm',dark)
    link('Shank','0 mm','0 mm',0,P('ShankLength'),P('LinkSection'),P('LinkSection'),'-Parameters.KneeAngle',alloy)
    link('Lever arm','0 mm','0 mm','Parameters.LinkSection',P('Lever'),'12 mm','12 mm','90 deg - Parameters.KneeAngle',bronze)
    section('Actuator')
    cyl('Anchor pin','6 mm','Parameters.LinkSection + 20 mm','-Parameters.Anchor',0,0,dark)
    link('Actuator body','-Parameters.Anchor','0 mm','Parameters.LinkSection + 12 mm','Parameters.ActuatorLength * 0.65',P('BodyDiameter'),P('BodyDiameter'),P('ActuatorAngle'),green)
    link('Actuator rod','-Parameters.Anchor','0 mm','Parameters.LinkSection + 12 mm + Parameters.BodyDiameter / 2 - 8 mm',P('ActuatorLength'),'16 mm','16 mm',P('ActuatorAngle'),bronze)
    cyl('Rod eye pin','5 mm','Parameters.BodyDiameter',P('TipX'),P('TipY'),P('LinkSection'),gold)

@assembly('46_SW_family','Strain wave size family')
def sw_family():
    dim('Pitch',110,'Spacing between candidates.')
    sizes=[('15',80,0.45,0.45,8),('30',80,0.45,0.45,8),('45',80,0.5,0.5,10)]
    for i,(name,z,m,w,f) in enumerate(sizes):
        section(f'{name} N.m candidate')
        k='S'+name
        integer(k+'Teeth',z,f'{name} N.m candidate flexspline teeth.')
        dim(k+'Module',m,'Module.')
        dim(k+'Wall',w,'Wall.')
        dim(k+'Face',f,'Face width.')
        formula(k+'Circ',f'Parameters.{k}Teeth + 2','Circular spline teeth.','App::PropertyInteger')
        formula(k+'Bore',f'Parameters.{k}Module * Parameters.{k}Teeth / 2 - Parameters.{k}Module - Parameters.{k}Wall','Flexspline bore.')
        formula(k+'Blank',f'Parameters.{k}Module * Parameters.{k}Circ / 2 + Parameters.{k}Module + 3 mm','Circular spline outer radius.')
        x=f'{i} * Parameters.Pitch'
        gear(f'{name} N.m circular spline',P(k+'Circ'),P(k+'Module'),P(k+'Face'),P(k+'Blank'),x,0,0,navy,f'180 deg / Parameters.{k}Circ',True,True)
        gear(f'{name} N.m flexspline',P(k+'Teeth'),P(k+'Module'),P(k+'Face'),P(k+'Bore'),x,0,0,alloy,0,False,True)

@assembly('47_PRS_family','Roller screw size family')
def prs_family():
    dim('Spacing',90,'Spacing between candidates.')
    dim('Stroke',100,'Stroke shared by the candidates.')
    sizes=[('1',12,4,1.0,16.0),('2p5',12,4,1.0,16.0),('5',16,4,1.25,21.25),('10',25,4,2.0,34.0),('20',32,4,2.0,44.0)]
    for i,(name,d,s,p,e) in enumerate(sizes):
        section(f'{name.replace("p",".")} kN candidate')
        k='L'+name
        dim(k+'Screw',d,'Screw pitch diameter.')
        integer(k+'Starts',s,'Starts.')
        dim(k+'Pitch',p,'Axial pitch.')
        dim(k+'Engagement',e,'Engagement.')
        formula(k+'Roller',f'Parameters.{k}Screw / Parameters.{k}Starts','Roller pitch diameter.')
        formula(k+'Nut',f'Parameters.{k}Screw + 2 * Parameters.{k}Roller','Nut pitch diameter.')
        formula(k+'Lead',f'Parameters.{k}Pitch * Parameters.{k}Starts','Lead.')
        x=f'{i} * Parameters.Spacing'
        cyl(f'{k} screw',f'Parameters.{k}Screw / 2',f'Parameters.Stroke + Parameters.{k}Engagement',x,0,0,alloy)
        helix(f'{k} lead',f'Parameters.{k}Screw / 2 + 0.01 mm',P(k+'Lead'),f'Parameters.Stroke + Parameters.{k}Engagement',x,0,0)
        ring(f'{k} nut',f'Parameters.{k}Nut / 2 + 4 mm',f'Parameters.{k}Nut / 2',P(k+'Engagement'),x,0,'Parameters.Stroke / 2',navy)
        for j in range(12):
            a=f'{30*j} deg'
            r=f'(Parameters.{k}Screw + Parameters.{k}Roller) / 2'
            cyl(f'{k} roller {j+1}',f'Parameters.{k}Roller / 2',P(k+'Engagement'),f'{x} + {r} * cos({a})',f'{r} * sin({a})','Parameters.Stroke / 2',green)

@assembly('48_R2_module_fixture','R2 fixture for SW-M0')
def r2_fixture():
    dim('AxisHeight',140,'R2 axis height above the bed.')
    dim('AxisOffset',130,'R2 axis offset across the bed.')
    dim('ModuleDiameter',catalog('modules.sw_motor_diameter_mm',59.79),'SW-M0 outside diameter.')
    dim('ModuleLength',88.2,'SW-M0 length.')
    dim('PlateRadius',74,'R2 interface plate radius.')
    dim('PlateThickness',12,'Interface plate thickness.')
    dim('ArmRadius',100,'Torque arm radius.')
    section('Fixture')
    box('Bed section',0,0,'-20 mm','300 mm','Parameters.AxisOffset * 2','20 mm',navy)
    plate=ring('Interface plate',P('PlateRadius'),'Parameters.ModuleDiameter / 2',P('PlateThickness'),'60 mm',P('AxisOffset'),P('AxisHeight'),alloy,X,
               holes=bolt_x(6,'Parameters.PlateRadius - 13 mm','3.3 mm'))
    box('Pedestal','50 mm','Parameters.AxisOffset - 50 mm',0,'30 mm','100 mm','Parameters.AxisHeight - Parameters.PlateRadius',dark)
    cyl('SW-M0 under test','Parameters.ModuleDiameter / 2',P('ModuleLength'),'20 mm',P('AxisOffset'),P('AxisHeight'),green,X)
    cyl('Output coupling','15 mm','30 mm','20 mm + Parameters.ModuleLength',P('AxisOffset'),P('AxisHeight'),gold,X)
    box('Torque arm','30 mm + Parameters.ModuleLength',P('AxisOffset'),'Parameters.AxisHeight - 5 mm','10 mm',P('ArmRadius'),'10 mm',bronze)
    cyl('Calibration weight','25 mm','60 mm','35 mm + Parameters.ModuleLength','Parameters.AxisOffset + Parameters.ArmRadius','Parameters.AxisHeight - 65 mm',red)
    sheet('Interface plate',plate)

@assembly('49_Roller_sorting','Roller sorting fixture')
def roller_sorting():
    dim('PlateLength',160,'Fixture plate length.')
    dim('PlateWidth',60,'Fixture plate width.')
    dim('PlateThickness',12,'Fixture plate thickness.')
    dim('RollerDiameter',catalog('prs.roller_pitch_diameter_mm',4),'Roller diameter.')
    dim('RollerLength',catalog('prs.engagement_mm',21.25),'Roller length.')
    integer('Stations',16,'Roller stations.')
    formula('StationPitch','(Parameters.PlateLength - 20 mm) / Parameters.Stations','Distance between stations.')
    section('Fixture')
    plate=box('Datum plate',0,0,0,P('PlateLength'),P('PlateWidth'),P('PlateThickness'),navy)
    for i in range(16):
        x=f'10 mm + ({i} + 0.5) * Parameters.StationPitch'
        cyl(f'Roller {i+1}','Parameters.RollerDiameter / 2',P('RollerLength'),x,'Parameters.PlateWidth / 2',P('PlateThickness'),alloy)
    box('Stop rail',0,'Parameters.PlateWidth / 2 + Parameters.RollerDiameter / 2',P('PlateThickness'),P('PlateLength'),'6 mm','8 mm',dark)
    box('Probe bridge',0,'Parameters.PlateWidth - 10 mm',P('PlateThickness'),P('PlateLength'),'10 mm','Parameters.RollerLength + 20 mm',green)
    cyl('Probe','3 mm','20 mm','10 mm + 0.5 * Parameters.StationPitch','Parameters.PlateWidth / 2','Parameters.PlateThickness + Parameters.RollerLength',red)
    sheet('Datum plate',plate)

@assembly('50_Module_assembly_jig','Module assembly jig')
def assembly_jig():
    dim('BaseLength',240,'Jig base length.')
    dim('BaseWidth',140,'Jig base width.')
    dim('BaseThickness',15,'Jig base thickness.')
    dim('HousingDiameter',59.1,'SW-M0 housing outside diameter.')
    dim('TubeDiameter',52.4,'PRS-M0 body outside diameter.')
    dim('NestHeight',20,'Nest height.')
    section('Jig')
    box('Base',0,0,0,P('BaseLength'),P('BaseWidth'),P('BaseThickness'),navy)
    a=ring('SW-M0 nest','Parameters.HousingDiameter / 2 + 8 mm','Parameters.HousingDiameter / 2',P('NestHeight'),'Parameters.BaseLength / 4','Parameters.BaseWidth / 2',P('BaseThickness'),alloy,
           holes=bolt_x(3,'Parameters.HousingDiameter / 2 + 4 mm','2 mm'))
    b=ring('PRS-M0 nest','Parameters.TubeDiameter / 2 + 8 mm','Parameters.TubeDiameter / 2',P('NestHeight'),'3 * Parameters.BaseLength / 4','Parameters.BaseWidth / 2',P('BaseThickness'),alloy,
           holes=bolt_x(3,'Parameters.TubeDiameter / 2 + 4 mm','2 mm'))
    cyl('Press column','10 mm','220 mm','Parameters.BaseLength / 2','Parameters.BaseWidth - 15 mm',P('BaseThickness'),dark)
    box('Press arm','Parameters.BaseLength / 4 - 10 mm','Parameters.BaseWidth / 2 - 10 mm','Parameters.BaseThickness + 200 mm','Parameters.BaseLength / 4 + 20 mm','20 mm','20 mm',dark)
    cyl('Press ram','8 mm','60 mm','Parameters.BaseLength / 4','Parameters.BaseWidth / 2','Parameters.BaseThickness + 140 mm',gold)
    sheet('SW-M0 nest',a); sheet('PRS-M0 nest',b)

if __name__=='__main__':
    print('catalog', 'loaded' if CATALOG else 'defaults', flush=True)
    for code,(title,fn) in jobs.items():
        if len(sys.argv)<3 or code[:2] in sys.argv[2:]:
            try:
                make(code,title,fn)
            except Exception:
                import traceback
                traceback.print_exc()
                if App.ActiveDocument:
                    App.closeDocument(App.ActiveDocument.Name)

