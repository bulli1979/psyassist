import Markdown from 'react-markdown';

export function MarkdownReply({ text }: { text: string }) {
  return (
    <div className="markdown">
      <Markdown skipHtml>{text}</Markdown>
    </div>
  );
}
