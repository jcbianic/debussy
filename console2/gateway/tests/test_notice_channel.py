"""flow.channel() : le canal Discord du Directeur, construit de guildery.conf, du fichier d'environnement du bot et du fichier de secrets (ce que bin/notify sourçait)."""
from guildery_gateway import flow


def test_env_file_reads_key_value_lines(tmp_path):
    p = tmp_path / "bot.env"
    p.write_text('# commentaire\nDISCORD_BOT_TOKEN="abc.def"\nexport OTHER=\'x y\'\nPLAIN=1\nbroken line\n')
    assert flow._env_file(str(p)) == {"DISCORD_BOT_TOKEN": "abc.def", "OTHER": "x y", "PLAIN": "1"}
    assert flow._env_file(str(tmp_path / "absent")) == {} and flow._env_file("") == {}


def test_the_channel_takes_the_bot_token_and_the_webhook_from_their_files(tmp_path, monkeypatch):
    bot, secrets = tmp_path / "bot.env", tmp_path / "secrets.env"
    bot.write_text("DISCORD_BOT_TOKEN=tok\n")
    secrets.write_text("DISCORD_WEBHOOK_URL=https://hook.example/1\n")
    monkeypatch.setenv("DISCORD_BOT_ENV", str(bot))
    monkeypatch.setenv("SECRETS_FILE", str(secrets))
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    ch = flow.channel()
    assert (ch._token, ch._webhook) == ("tok", "https://hook.example/1") and ch._channel and ch._director
