// "I do not have a code": tells her what to do.
import { Heading, Page } from '../../components/auth';

export default function NoCode() {
  return (
    <Page>
      <Heading title="Ask your nurse at the SNCU for a link code. She can make one for you in a minute." />
    </Page>
  );
}
