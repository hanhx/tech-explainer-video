"""List or resolve this machine's optional voice profiles (Qwen Base, MiniMax, or macOS say).

This helper validates voice profile configuration and returns synthesis
conditions. It does not generate speech, change project audio, download models,
read secret credentials, or update defaults.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path


def default_config():
    explicit=os.environ.get('MANIM_VOICE_CONFIG')
    if explicit:return Path(explicit).expanduser()
    config_home=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))
    return config_home/'manim-tech-explainer-video/voices.json'


def load_config(path):
    path=Path(path).expanduser()
    if not path.is_file():
        raise ValueError(f'No local voice registry: {path}; use supplied audio or configure a reference first')
    data=json.loads(path.read_text())
    if not isinstance(data,dict) or data.get('schema_version')!=1 or not isinstance(data.get('profiles'),dict):
        raise ValueError('Expected schema_version=1 and profiles mapping')
    return data


def local_path(value,label):
    if not isinstance(value,str) or not value:
        raise ValueError(f'{label}: missing path')
    path=Path(os.path.expandvars(value)).expanduser()
    if not path.is_absolute():raise ValueError(f'{label}: expected an absolute or home-relative local path')
    # Preserve the venv executable spelling rather than resolving its symlink.
    return path


def resolve(path,choice=None):
    data=load_config(path)
    name=choice or data.get('default_profile')
    if name=='candidate':name=data.get('candidate_profile')
    if name=='draft':name=data.get('draft_profile') or 'draft'
    profiles=data['profiles']
    if name not in profiles:
        matches=[key for key,item in profiles.items() if name in item.get('aliases',[])]
        if len(matches)!=1:raise ValueError(f'Unknown or ambiguous voice profile: {name}')
        name=matches[0]
    profile=profiles[name]
    if not isinstance(profile,dict):raise ValueError(f'{name}: expected profile mapping')
    backend=profile.get('backend')
    processing=profile.get('processing',{})
    if not isinstance(processing,dict):raise ValueError(f'{name}: processing must be a mapping')
    tempo=processing.get('tempo',1.0)
    if isinstance(tempo,bool) or not isinstance(tempo,(int,float)) or not math.isfinite(tempo) or not .5<=tempo<=2:
        raise ValueError(f'{name}: tempo must be a finite number from 0.5 to 2')
    from process_narration import validate_denoise, validate_edge_trim
    validate_denoise(processing.get('denoise'))
    validate_edge_trim(processing.get('edge_trim'))
    from master_voice import validate_mastering
    validate_mastering(processing.get('mastering'))
    settings=profile.get('generation',{})
    if not isinstance(settings,dict):raise ValueError(f'{name}: generation must be a mapping')

    if backend=='qwen3-tts-base':
        ref=local_path(profile.get('reference_audio'),f'{name}.reference_audio')
        if not ref.is_file():raise ValueError(f'{name}: reference audio missing: {ref}')
        digest=hashlib.sha256(ref.read_bytes()).hexdigest()
        if digest!=profile.get('reference_sha256'):
            raise ValueError(f'{name}: reference_sha256 mismatch; selected reference changed')
        transcript=profile.get('reference_text')
        if not isinstance(transcript,str) or not transcript.strip():
            raise ValueError(f'{name}: reference_text is required')
        runtime=data.get('runtime',{})
        if not isinstance(runtime,dict):raise ValueError('runtime must be a mapping')
        python=local_path(runtime.get('python'),'runtime.python')
        model=local_path(runtime.get('model_path'),'runtime.model_path')
        if not python.is_file():raise ValueError(f'Missing local TTS interpreter: {python}')
        if not (model/'config.json').is_file():raise ValueError(f'Missing local Base model: {model}')
        model_config=json.loads((model/'config.json').read_text())
        if model_config.get('tts_model_type')!='base':raise ValueError('Configured model is not Qwen Base')
        if 'speaker' in settings or 'instruct' in settings:
            raise ValueError(f'{name}: Base reference cloning does not use speaker or instruct')
        conditions=dict(id=name,backend=backend,model_id=runtime.get('model_id'),
                        reference_sha256=digest,reference_text=transcript,
                        generation=settings,processing=processing,default_seed=profile.get('default_seed',1234))
        if profile.get('delivery_style'):
            conditions['delivery_style']=profile['delivery_style']
        fingerprint=hashlib.sha256(json.dumps(conditions,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        return dict(**conditions,label=profile.get('label',name),reference_audio=str(ref),
                    runtime={**runtime,'python':str(python),'model_path':str(model)},
                    profile_fingerprint=fingerprint,review_scope=profile.get('review_scope','not recorded'))

    if backend=='minimax-t2a-v2':
        voice_id=profile.get('voice_id')
        model=profile.get('model')
        if not isinstance(voice_id,str) or not voice_id.strip():
            raise ValueError(f'{name}: voice_id is required')
        if not isinstance(model,str) or not model.strip():
            raise ValueError(f'{name}: model is required')
        base_url=(profile.get('base_url') or 'https://api.minimaxi.com').strip().rstrip('/')
        if not isinstance(base_url,str) or not base_url.startswith('https://'):
            raise ValueError(f'{name}: base_url must start with https://')
        api_key_env=profile.get('api_key_env') or 'MINIMAX_API_KEY'
        group_id_env=profile.get('group_id_env') or 'MINIMAX_GROUP_ID'
        base_url_env=profile.get('base_url_env') or 'MINIMAX_BASE_URL'
        for env_label,env_val in (('api_key_env',api_key_env),('group_id_env',group_id_env),('base_url_env',base_url_env)):
            if not isinstance(env_val,str) or not env_val.strip():
                raise ValueError(f'{name}: {env_label} must be a non-empty string')
        secrets_raw=profile.get('secrets_file')
        secrets_path=local_path(secrets_raw,f'{name}.secrets_file') if secrets_raw else Path(path).expanduser().resolve().parent/'secrets.env'
        ref=local_path(profile['reference_audio'],f'{name}.reference_audio') if profile.get('reference_audio') else None
        ref_sha=profile.get('reference_sha256')
        if ref is not None and ref_sha is not None:
            if not ref.is_file():raise ValueError(f'{name}: reference audio missing: {ref}')
            if hashlib.sha256(ref.read_bytes()).hexdigest()!=ref_sha:
                raise ValueError(f'{name}: reference_sha256 mismatch; selected reference changed')
        conditions=dict(id=name,backend=backend,model=model,voice_id=voice_id,
                        generation=settings,processing=processing,default_seed=profile.get('default_seed',1234))
        if profile.get('delivery_style'):
            conditions['delivery_style']=profile['delivery_style']
        if ref_sha:
            conditions['reference_sha256']=ref_sha
        fingerprint=hashlib.sha256(json.dumps(conditions,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        resolved=dict(**conditions,label=profile.get('label',name),base_url=base_url,
                      api_key_env=api_key_env,group_id_env=group_id_env,base_url_env=base_url_env,
                      secrets_file=str(secrets_path),profile_fingerprint=fingerprint,
                      review_scope=profile.get('review_scope','not recorded'))
        if ref is not None:
            resolved['reference_audio']=str(ref)
        return resolved

    if backend=='macos-say':
        voice=profile.get('voice') or 'Tingting'
        if not isinstance(voice,str) or not voice.strip():
            raise ValueError(f'{name}: voice must be a non-empty string')
        rate=profile.get('rate',230)
        if isinstance(rate,bool) or not isinstance(rate,(int,float)) or not math.isfinite(rate) or not 80<=rate<=450:
            raise ValueError(f'{name}: rate must be a finite number from 80 to 450')
        sample_rate=profile.get('sample_rate',24000)
        if isinstance(sample_rate,bool) or not isinstance(sample_rate,int) or not 8000<=sample_rate<=48000:
            raise ValueError(f'{name}: sample_rate must be an integer from 8000 to 48000')
        conditions=dict(id=name,backend=backend,voice=voice,rate=rate,sample_rate=sample_rate,
                        generation=settings,processing=processing,default_seed=profile.get('default_seed',1234))
        if profile.get('delivery_style'):
            conditions['delivery_style']=profile['delivery_style']
        fingerprint=hashlib.sha256(json.dumps(conditions,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        return dict(**conditions,label=profile.get('label',name),profile_fingerprint=fingerprint,
                    review_scope=profile.get('review_scope','not recorded'))

    raise ValueError(f'{name}: unsupported voice backend: {backend}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=default_config())
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('list')
    selected=sub.add_parser('resolve')
    selected.add_argument('profile',nargs='?')
    selected.add_argument('--output',type=Path)
    args=parser.parse_args()
    try:
        if args.command=='list':
            if not args.config.is_file():
                result=dict(configured=False,profiles=[])
            else:
                data=load_config(args.config)
                result=dict(configured=True,default_profile=data.get('default_profile'),
                            draft_profile=data.get('draft_profile'),
                            candidate_profile=data.get('candidate_profile'),profiles=[
                                dict(id=name,label=item.get('label',name)) for name,item in data['profiles'].items()])
        else:
            result=resolve(args.config,args.profile)
            if args.output:
                args.output.parent.mkdir(parents=True,exist_ok=True)
                temp=args.output.with_name(args.output.name+'.new')
                temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
                temp.replace(args.output)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError,TypeError) as error:
        parser.exit(1,f'Voice profile failed: {error}\n')


if __name__=='__main__':main()
